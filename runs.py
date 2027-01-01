"""Background pipeline runs that outlive any single browser connection."""

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator

from orchestrator import run_pipeline

# Cancel a run once nobody has been connected to it for this long.
ABANDON_AFTER = 5 * 60
# Keep a finished run this long so a returning browser can still fetch it.
KEEP_FINISHED_FOR = 60 * 60
# Send something at least this often so proxies don't close a quiet stream.
KEEPALIVE_EVERY = 15

# A dedicated handler, rather than logging.basicConfig, keeps library loggers
# quiet: HTTP client logs can include request URLs that contain API keys.
logger = logging.getLogger("research_agent")
logger.setLevel(logging.INFO)
logger.propagate = False
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_handler)


class Run:
    def __init__(self, query: str):
        self.id = uuid.uuid4().hex
        self.query = query
        self.finished = False
        self._events: list[dict] = []
        self._changed = asyncio.Event()
        self._subscribers = 0
        self._timer: asyncio.TimerHandle | None = None
        self._task = asyncio.create_task(self._execute())
        self._start_abandon_timer()

    def _log(self, message: str) -> None:
        self._publish({"type": "log", "message": message})
        for line in message.splitlines():
            if line.strip():
                logger.info("[%s] %s", self.id[:8], line)

    def _publish(self, event: dict) -> None:
        self._events.append(event)
        # Wake everyone waiting on the old Event; later waiters use the new one.
        self._changed.set()
        self._changed = asyncio.Event()

    async def _execute(self) -> None:
        started = time.monotonic()
        logger.info("[%s] run started", self.id[:8])
        try:
            _, report = await run_pipeline(self.query, log=self._log)
            self._publish({"type": "report", "content": report})
            self._finish({"type": "done"})
            outcome = "finished"
        except asyncio.CancelledError:
            self._finish({
                "type": "error",
                "message": "This run was cancelled because the page was disconnected for too long.",
            })
            outcome = "cancelled"
        except Exception as e:
            logger.exception("[%s] run failed", self.id[:8])
            self._finish({"type": "error", "message": str(e) or type(e).__name__})
            outcome = "failed"
        logger.info("[%s] run %s after %.0fs", self.id[:8], outcome, time.monotonic() - started)

    def _finish(self, event: dict) -> None:
        self.finished = True
        self._publish(event)
        self._stop_timer()
        self._timer = asyncio.get_running_loop().call_later(
            KEEP_FINISHED_FOR, _runs.pop, self.id, None
        )

    def _start_abandon_timer(self) -> None:
        self._timer = asyncio.get_running_loop().call_later(ABANDON_AFTER, self._abandon)

    def _stop_timer(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _abandon(self) -> None:
        logger.info("[%s] nobody connected for %ss, cancelling", self.id[:8], ABANDON_AFTER)
        self._task.cancel()

    async def subscribe(self, after: int = 0) -> AsyncIterator[dict | None]:
        """Yield events from index `after` on, or None when a keepalive is due."""
        self._subscribers += 1
        if not self.finished:
            self._stop_timer()
        logger.info("[%s] browser connected (from event %d)", self.id[:8], after)
        try:
            while True:
                while after < len(self._events):
                    yield self._events[after]
                    after += 1
                if self.finished:
                    return
                try:
                    await asyncio.wait_for(self._changed.wait(), KEEPALIVE_EVERY)
                except TimeoutError:
                    yield None
        finally:
            self._subscribers -= 1
            if not self.finished:
                logger.info("[%s] browser disconnected", self.id[:8])
                if self._subscribers == 0:
                    self._start_abandon_timer()


_runs: dict[str, Run] = {}


def start_run(query: str) -> Run:
    run = Run(query)
    _runs[run.id] = run
    return run


def get_run(run_id: str) -> Run | None:
    return _runs.get(run_id)
