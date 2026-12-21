"""Set export policy before importing model and graph clients."""
import os
from pathlib import Path

from dotenv import load_dotenv


def configure_tracing() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    # Prior releases shipped tracing enabled. Do not reuse that default as consent.
    enabled = os.getenv("QUANTMIND_EXPORT_TRACES", "").lower() == "true"
    for key in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING",
                "LANGSMITH_TRACING_V2"):
        os.environ[key] = "true" if enabled else "false"
