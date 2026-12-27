import pytest

from backend.app.core.orchestrator import decide, dispatch, execute, receive, start, toggle
from backend.app.database import Store
from backend.app.services.scheduling import DATA


@pytest.mark.parametrize("action", ["stop", "quarantine"])
def test_late_result_discarded_after_stop_or_quarantine(lab, action):
    reg, s, t = lab
    job = dispatch(s, t)
    if action == "stop":
        decide(s, t, "stop", "")
    else:
        toggle(s, "scout", True)
    assert not receive(s, t, execute(reg, job))
    assert not dispatch(s, t) and t["status"] == "STOPPED" and not s["credits"]
    with pytest.raises(ValueError):
        decide(s, t, "approve", "")


def test_restart_interrupts_running_task(tmp_path):
    db = Store(tmp_path)
    with db.edit() as s:
        start(s, DATA["requests"][0])
    assert Store(tmp_path).read()["tasks"][0]["status"] == "STOPPED"
