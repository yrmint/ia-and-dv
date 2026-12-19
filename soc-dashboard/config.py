import json
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"
PROCESSED_DIR = PROJECT_ROOT / "dataops" / "storage" / "processed"
CURRENT_BATCH_PATH = PROCESSED_DIR / "current.json"


def resolve_soc_data_path() -> Path:
    """Resolve an explicit override or the latest successfully published batch."""
    override = os.getenv("SOC_DATA_PATH")
    if override:
        path = Path(override).expanduser()
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        path = path.resolve()
        if not path.is_file():
            raise FileNotFoundError(f"SOC_DATA_PATH does not point to a file: {path}")
        return path

    if not CURRENT_BATCH_PATH.is_file():
        raise FileNotFoundError(
            f"Published SOC dataset pointer not found: {CURRENT_BATCH_PATH}. "
            "Run `uv run python -m dataops.pipeline --source <file.parquet>` first."
        )

    pointer = json.loads(CURRENT_BATCH_PATH.read_text(encoding="utf-8"))
    relative_path = Path(pointer["cleaned_path"])
    if relative_path.is_absolute():
        raise ValueError("current.json cleaned_path must be relative to processed storage.")

    path = (PROCESSED_DIR / relative_path).resolve()
    if not path.is_relative_to(PROCESSED_DIR.resolve()):
        raise ValueError("current.json points outside the processed storage directory.")
    if not path.is_file():
        raise FileNotFoundError(f"Published SOC dataset does not exist: {path}")
    return path


DATA_PATH = resolve_soc_data_path()

APP_TITLE = "SOC Incident Dashboard"
