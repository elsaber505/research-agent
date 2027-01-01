"""Download paper PDFs from links that anyone could have submitted."""

import asyncio
import ipaddress
import logging
import socket

import httpx

_MAX_BYTES = 30 * 1024 * 1024
_TOTAL_TIMEOUT = 60.0  # seconds for the whole download, including redirects
_STEP_TIMEOUT = 30.0  # seconds for any single connect or read

logger = logging.getLogger("research_agent")


async def _public_addresses(host: str, port: int) -> list[str]:
    """Resolve a host to its public IPv4 addresses."""
    infos = await asyncio.get_running_loop().getaddrinfo(
        host, port, family=socket.AF_INET, type=socket.SOCK_STREAM
    )
    addresses = [ipaddress.ip_address(info[4][0]) for info in infos]
    return [str(a) for a in addresses if a.is_global and not a.is_multicast]


class _PublicOnlyTransport(httpx.AsyncHTTPTransport):
    """Connect only to public addresses, so links can't reach internal services.

    This runs for every redirect too. It connects to the exact address it
    checked, so a hostname can't resolve differently between check and connect.
    """

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        url = request.url
        port = url.port or (443 if url.scheme == "https" else 80)
        addresses = await _public_addresses(url.host, port)
        if not addresses:
            raise httpx.ConnectError(f"{url.host} has no public address", request=request)

        # The Host header is already set; TLS still verifies the original name
        request.extensions = {**request.extensions, "sni_hostname": url.host}
        try:
            for i, address in enumerate(addresses):
                request.url = url.copy_with(host=address)
                try:
                    return await super().handle_async_request(request)
                except (httpx.ConnectError, httpx.ConnectTimeout):
                    if i == len(addresses) - 1:
                        raise
        finally:
            request.url = url  # httpx resolves relative redirects against this


async def fetch_pdf(url: str) -> bytes | None:
    """Return the file at `url`, or None if it can't be downloaded safely."""
    if not url:
        return None
    # No keep-alive: connections are pooled by IP, which different sites can share
    transport = _PublicOnlyTransport(limits=httpx.Limits(max_keepalive_connections=0))
    try:
        async with (
            asyncio.timeout(_TOTAL_TIMEOUT),
            httpx.AsyncClient(
                transport=transport,
                trust_env=False,  # a configured proxy would bypass the transport
                follow_redirects=True,
                timeout=_STEP_TIMEOUT,
            ) as client,
            client.stream("GET", url) as response,
        ):
            response.raise_for_status()
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body += chunk
                if len(body) > _MAX_BYTES:
                    raise ValueError(f"larger than {_MAX_BYTES // 1024 // 1024} MB")
            return bytes(body)
    except Exception as e:
        logger.warning("could not download PDF %s: %s", url, str(e) or type(e).__name__)
        return None
