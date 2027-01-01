import json
from contextlib import aclosing
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from runs import Run, get_run, start_run

app = FastAPI()


class RunRequest(BaseModel):
    query: str


async def _sse(run: Run, after: int):
    async with aclosing(run.subscribe(after)) as events:
        async for event in events:
            # Lines starting with ":" are SSE comments, which clients ignore
            yield ": keepalive\n\n" if event is None else f"data: {json.dumps(event)}\n\n"


@app.post("/api/runs")
async def create_run(request: RunRequest):
    return {"run_id": start_run(request.query).id}


@app.get("/api/runs/{run_id}/stream")
async def stream_run(run_id: str, after: Annotated[int, Query(ge=0)] = 0):
    """Stream a run's events. `after` is how many the client already has."""
    run = get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return StreamingResponse(
        _sse(run, after),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


_DIST = Path(__file__).parent / "web" / "dist"

if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

@app.get("/")
async def index():
    return FileResponse(_DIST / "index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}
