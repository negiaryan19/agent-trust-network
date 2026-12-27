"""Loads the synthetic school laboratory dataset from data/*.json."""

import json
from pathlib import Path

from ..config import DATA_DIR


def load_catalogue(data_dir: Path = DATA_DIR) -> dict:
    labs = json.loads((data_dir / "laboratories.json").read_text())
    bookings = json.loads((data_dir / "bookings.json").read_text())
    activities = json.loads((data_dir / "activities.json").read_text())
    sample_tasks = json.loads((data_dir / "sample_tasks.json").read_text())
    return {
        "version": 1,
        "synthetic": True,
        "day": labs["day"],
        "policy": activities["policy"],
        "slots": labs["slots"],
        "activities": activities["activities"],
        "rooms": labs["rooms"],
        "bookings": bookings,
        "requests": sample_tasks,
    }


DATA = load_catalogue()
