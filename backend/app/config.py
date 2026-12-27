"""Runtime configuration and directory paths for Relay."""

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"


def get_relay_home(override: Path | str | None = None) -> Path:
    if override is not None:
        return Path(override)
    return Path(os.getenv("RELAY_HOME", str(ROOT_DIR / ".relay")))
