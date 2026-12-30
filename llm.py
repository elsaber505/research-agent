"""Shared entry point for model calls, so they all count towards one rate limit."""

import asyncio
import logging
import time
from collections import deque

import litellm

from config import GEMINI_CALLS_PER_MINUTE

_WINDOW = 60.0  # seconds
_TIMEOUT = 300.0  # seconds to wait for a reply before giving up on a call
_RETRY_DELAYS = (5, 15, 40)  # seconds; together these outlast a per-minute rate limit
_TEMPORARY_ERRORS = (
    TimeoutError,
    litellm.Timeout,
    litellm.APIConnectionError,
    litellm.InternalServerError,
    litellm.RateLimitError,
    litellm.ServiceUnavailableError,
)

logger = logging.getLogger("research_agent")


class _Throttle:
    """Allow at most `limit` calls to start in any `_WINDOW` seconds."""

    def __init__(self, limit: int):
        self._limit = limit
        self._starts: deque[float] = deque()

    async def wait(self) -> None:
        while True:
            now = time.monotonic()
            while self._starts and now - self._starts[0] >= _WINDOW:
                self._starts.popleft()
            if len(self._starts) < self._limit:
                self._starts.append(now)
                return
            await asyncio.sleep(_WINDOW - (now - self._starts[0]))


_gemini_throttle = _Throttle(GEMINI_CALLS_PER_MINUTE) if GEMINI_CALLS_PER_MINUTE else None


async def complete(**kwargs):
    """Call litellm.acompletion, with rate limiting, a timeout and retries for Gemini."""
    if not kwargs["model"].startswith("gemini/"):
        return await litellm.acompletion(**kwargs)

    for delay in (*_RETRY_DELAYS, None):
        if _gemini_throttle:
            await _gemini_throttle.wait()
        try:
            # litellm's own default would wait 100 minutes for a reply
            async with asyncio.timeout(_TIMEOUT):
                return await litellm.acompletion(**kwargs)
        except _TEMPORARY_ERRORS as e:
            if delay is None:
                if isinstance(e, TimeoutError):
                    raise TimeoutError(f"Gemini did not reply within {_TIMEOUT:.0f}s") from e
                raise
            logger.warning("Gemini call failed (%s), retrying in %ss", type(e).__name__, delay)
            await asyncio.sleep(delay)
