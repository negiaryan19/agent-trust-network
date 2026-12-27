"""Shared isolated temporary database fixtures for Relay tests."""

import pytest

from backend.app.core.orchestrator import decide, dispatch, execute, receive, start
from backend.app.database import Store
from backend.app.services.scheduling import DATA


@pytest.fixture
def lab(tmp_path):
    db = Store(tmp_path)
    state = db.read()
    task = start(state, DATA["requests"][0])
    return db.registry, state, task


def complete_task(registry, state, task):
    for _ in range(6):
        if task["status"] != "RUNNING":
            break
        assert receive(state, task, execute(registry, dispatch(state, task)))
    assert task["status"] == "AWAITING_APPROVAL"
    decide(state, task, "approve", "")
