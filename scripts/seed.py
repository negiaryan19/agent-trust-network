"""Initialize Relay's synthetic SQLite database and report seeded identities."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config import get_relay_home  # noqa: E402
from backend.app.database import Store  # noqa: E402


def main():
    home = get_relay_home()
    store = Store(home)
    state = store.read()
    print(f"Seeded Relay database at: {store.path}")
    print(f"Session ID: {state['id']}")
    print(f"Agents ({len(state['agents'])}):")
    for aid, a in state["agents"].items():
        print(f"  - {a['name']} ({aid}) · {a['skill']} · trust {a['scores'][a['skill']]} · {a['fingerprint']}")


if __name__ == "__main__":
    main()
