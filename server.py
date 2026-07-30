import asyncio
import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from orchestrator import run_pipeline

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class RunRequest(BaseModel):
    query: str


async def _stream_pipeline(query: str):
    queue: asyncio.Queue = asyncio.Queue()

    async def _run():
        try:
            _, report = await run_pipeline(query, log=queue.put_nowait)
            await queue.put({"type": "report", "content": report})
        except Exception as e:
            await queue.put({"type": "error", "message": str(e)})
        finally:
            await queue.put(None)

    asyncio.create_task(_run())

    while True:
        item = await queue.get()
        if item is None:
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
            break
        if isinstance(item, dict):
            yield f"data: {json.dumps(item)}\n\n"
        else:
            yield f"data: {json.dumps({'type': 'log', 'message': item})}\n\n"


@app.post("/api/run")
async def run(request: RunRequest):
    return StreamingResponse(
        _stream_pipeline(request.query),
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
