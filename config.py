import os


def _optional(name: str, default: str | None = None) -> str | None:
    """Read an env var, treating empty or "none" as None."""
    value = os.getenv(name, default)
    if value is None or value.strip().lower() in ("", "none"):
        return None
    return value


STRONG_MODEL = os.getenv("STRONG_MODEL", "gemini/gemini-3.1-flash-lite")
STRONG_API_BASE = _optional("STRONG_API_BASE")
FAST_MODEL = os.getenv("FAST_MODEL", "ollama_chat/qwen3.5:9b")
FAST_API_BASE = _optional("FAST_API_BASE", "http://localhost:11434")

# number of papers to read in parallel at once; None = all at once
_batch = _optional("READER_BATCH_SIZE", "1")
READER_BATCH_SIZE = int(_batch) if _batch is not None else None

# The free tier allows 15 a minute. Stay one below, since calls can reach Google
# slightly closer together than they were sent. None = unlimited.
_gemini_calls = _optional("GEMINI_CALLS_PER_MINUTE", "14")
GEMINI_CALLS_PER_MINUTE = int(_gemini_calls) if _gemini_calls is not None else None
