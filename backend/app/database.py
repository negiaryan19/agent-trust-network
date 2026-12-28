"""Persistent SQLite database (atomic session snapshots + 10 normalized tables)."""

import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from .core.policy import SEEDS
from .core.state_machine import has_active_task
from .identity.registration import Registry
from .identity.signatures import digest
from .services.event_service import audit_log, ensure_defaults, event, now_iso, uid

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    n INTEGER PRIMARY KEY,
    body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS session_meta (
    n INTEGER PRIMARY KEY,
    session_id TEXT UNIQUE NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agents (
    session_n INTEGER NOT NULL,
    id TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    owner TEXT NOT NULL,
    public_key TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    capabilities TEXT NOT NULL,
    permissions TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    availability TEXT NOT NULL,
    quarantine_status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (session_n, id)
);
CREATE TABLE IF NOT EXISTS capability_scores (
    session_n INTEGER NOT NULL,
    agent_id TEXT NOT NULL,
    capability TEXT NOT NULL,
    score INTEGER NOT NULL CHECK (score >= 0 AND score <= 100),
    updated_at TEXT NOT NULL,
    PRIMARY KEY (session_n, agent_id, capability)
);
CREATE TABLE IF NOT EXISTS tasks (
    session_n INTEGER NOT NULL,
    id TEXT NOT NULL,
    original_request TEXT NOT NULL,
    structured_requirements TEXT,
    status TEXT NOT NULL,
    current_step TEXT NOT NULL,
    current_attempt INTEGER NOT NULL,
    manual INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    stopped_at TEXT,
    final_result TEXT,
    PRIMARY KEY (session_n, id)
);
CREATE TABLE IF NOT EXISTS task_participants (
    session_n INTEGER NOT NULL,
    task_id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    role TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    participation_status TEXT NOT NULL,
    PRIMARY KEY (session_n, task_id, agent_id, role, attempt)
);
CREATE TABLE IF NOT EXISTS artifacts (
    session_n INTEGER NOT NULL,
    id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    step TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    content TEXT NOT NULL,
    content_fingerprint TEXT NOT NULL,
    signature TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (session_n, id)
);
CREATE TABLE IF NOT EXISTS reviews (
    session_n INTEGER NOT NULL,
    id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    reviewer_id TEXT NOT NULL,
    reviewed_agent_id TEXT NOT NULL,
    artifact_id TEXT NOT NULL,
    review_content TEXT NOT NULL,
    signature TEXT NOT NULL,
    decision TEXT NOT NULL,
    rejection_reason TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (session_n, id),
    UNIQUE (session_n, artifact_id, reviewer_id)
);
CREATE TABLE IF NOT EXISTS trust_events (
    session_n INTEGER NOT NULL,
    id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    capability TEXT NOT NULL,
    task_id TEXT NOT NULL,
    artifact_id TEXT NOT NULL,
    previous_score INTEGER NOT NULL,
    delta INTEGER NOT NULL,
    new_score INTEGER NOT NULL,
    reason TEXT NOT NULL,
    event_key TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (session_n, id),
    UNIQUE (session_n, event_key)
);
CREATE TABLE IF NOT EXISTS audit_events (
    session_n INTEGER NOT NULL,
    id TEXT NOT NULL,
    task_id TEXT,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    permission TEXT,
    outcome TEXT NOT NULL,
    signature_status TEXT,
    evidence_reference TEXT,
    trust_impact TEXT,
    detail TEXT,
    scenario TEXT,
    timestamp TEXT NOT NULL,
    PRIMARY KEY (session_n, id)
);
CREATE TABLE IF NOT EXISTS security_incidents (
    session_n INTEGER NOT NULL,
    id TEXT NOT NULL,
    scenario_type TEXT NOT NULL,
    claimed_identity TEXT NOT NULL,
    verified_actor TEXT NOT NULL,
    attempted_action TEXT NOT NULL,
    response TEXT NOT NULL,
    outcome TEXT NOT NULL,
    reputation_impact TEXT NOT NULL,
    evidence_reference TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (session_n, id)
);
"""


def _sync_normalized(conn: sqlite3.Connection, n: int, state: dict):
    ensure_defaults(state)
    ts = now_iso()
    conn.execute(
        "INSERT OR IGNORE INTO session_meta(n, session_id, created_at) VALUES (?, ?, ?)",
        (n, state["id"], state.get("created_at", ts)),
    )
    for tbl in (
        "agents",
        "capability_scores",
        "tasks",
        "task_participants",
        "artifacts",
        "reviews",
        "trust_events",
        "audit_events",
        "security_incidents",
    ):
        conn.execute(f"DELETE FROM {tbl} WHERE session_n = ?", (n,))

    for aid, a in state["agents"].items():
        caps = a.get("capabilities") or (
            [a["skill"], "review"] if a["skill"] != "review" else ["review"]
        )
        conn.execute(
            "INSERT INTO agents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                n,
                aid,
                a["name"],
                a.get("description", ""),
                a["owner"],
                a["public"],
                a["fingerprint"],
                json.dumps(caps),
                json.dumps(a["permissions"]),
                "VERIFIED" if a.get("approved") else "PENDING",
                "ONLINE" if a.get("online", True) else "OFFLINE",
                "QUARANTINED" if a.get("quarantined") else "ACTIVE",
                a.get("created_at", ts),
            ),
        )
        for cap, score in a["scores"].items():
            conn.execute(
                "INSERT INTO capability_scores VALUES (?, ?, ?, ?, ?)",
                (n, aid, cap, int(score), ts),
            )

    for t in state["tasks"]:
        created = t.get("created_at") or (t["events"][0]["time"] if t["events"] else ts)
        updated = t.get("updated_at") or (t["events"][-1]["time"] if t["events"] else ts)
        interp = t.get("accepted", {}).get("interpret", {}).get("body", {}).get("output")
        conn.execute(
            "INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                n,
                t["id"],
                json.dumps(t["request"]),
                json.dumps(interp) if interp else None,
                t["status"],
                t["step"],
                int(t["attempt"]),
                1 if t.get("manual") else 0,
                created,
                updated,
                t.get("stopped_at"),
                json.dumps(t["final"]) if "final" in t else None,
            ),
        )
        accepted_ids = {x["body"]["message"] for x in t.get("accepted", {}).values()}
        seen_participants = set()
        for env in t.get("artifacts", []):
            body = env["body"]
            pkey = (body["actor"], body["step"], int(body["attempt"]))
            p_status = "ACCEPTED" if body["message"] in accepted_ids else "RECORDED"
            if pkey not in seen_participants:
                seen_participants.add(pkey)
                conn.execute(
                    "INSERT INTO task_participants VALUES (?, ?, ?, ?, ?, ?)",
                    (n, t["id"], body["actor"], body["step"], int(body["attempt"]), p_status),
                )
            v_status = "ACCEPTED" if body["message"] in accepted_ids else "RECORDED"
            if body["step"] == "schedule" and body["actor"] in t.get("blocked", []):
                v_status = "REJECTED"
            conn.execute(
                "INSERT INTO artifacts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    n,
                    body["message"],
                    t["id"],
                    body["actor"],
                    body["step"],
                    int(body["attempt"]),
                    json.dumps(body["output"]),
                    digest(body),
                    env["signature"],
                    v_status,
                    env.get("received_at", updated),
                ),
            )

    for r in state.get("reviews", []):
        b = r["body"]
        conn.execute(
            "INSERT INTO reviews VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                n,
                b["message"],
                b["task"],
                b["reviewer"],
                b["author"],
                b["artifact"],
                b["text"],
                r["signature"],
                "ACCEPTED",
                None,
                r.get("created_at", b.get("created_at", ts)),
            ),
        )

    for te in state.get("trust_events", []):
        conn.execute(
            "INSERT INTO trust_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                n,
                te["id"],
                te["agent_id"],
                te["capability"],
                te["task_id"],
                te["artifact_id"],
                int(te["previous_score"]),
                int(te["delta"]),
                int(te["new_score"]),
                te["reason"],
                te["event_key"],
                te["created_at"],
            ),
        )

    for ae in state.get("audit_events", []):
        conn.execute(
            "INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                n,
                ae["id"],
                ae.get("task_id"),
                ae["actor"],
                ae["action"],
                ae.get("permission"),
                ae["outcome"],
                ae.get("signature_status"),
                ae.get("evidence_reference"),
                ae.get("trust_impact"),
                ae.get("detail", ""),
                ae.get("scenario"),
                ae["timestamp"],
            ),
        )

    for inc in state.get("incidents", []):
        conn.execute(
            "INSERT INTO security_incidents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                n,
                inc["id"],
                inc["scenario_type"],
                inc["claimed_identity"],
                inc["verified_actor"],
                inc["attempted_action"],
                inc["response"],
                inc["outcome"],
                inc["reputation_impact"],
                inc.get("evidence_reference"),
                inc["created_at"],
            ),
        )


class Store:
    def __init__(self, home: Path | str):
        home_path = Path(home)
        home_path.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = home_path / "demo.sqlite3"
        self.registry = Registry(home_path)
        with closing(self._connect()) as c, c:
            c.executescript(SCHEMA_SQL)
            if not c.execute("SELECT 1 FROM sessions").fetchone():
                self._create_session(c)
        with self.edit() as state:
            ensure_defaults(state)
            for t in state["tasks"]:
                if t["status"] == "RUNNING":
                    t["status"] = "STOPPED"
                    t["assignment"] = None
                    t["stopped_at"] = now_iso()
                    t["updated_at"] = t["stopped_at"]
                    event(
                        t,
                        "Run interrupted",
                        "Restarted safely without dispatching further work.",
                        "warn",
                    )
                    audit_log(
                        state,
                        actor="system",
                        action="server_restart_interrupt",
                        outcome="STOPPED",
                        task_id=t["id"],
                        detail="In-progress run halted safely after server restart.",
                    )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=5.0)
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn

    def _create_session(self, c: sqlite3.Connection) -> dict:
        state = {
            "id": uid(),
            "created_at": now_iso(),
            "agents": {},
            "tasks": [],
            "reports": [],
            "reviews": [],
            "review_attempts": [],
            "seen": [],
            "credits": [],
            "trust_events": [],
            "audit_events": [],
            "incidents": [],
            "judge": {"inspected_agents": [], "evidence_exports": []},
        }
        for seed in SEEDS:
            self.registry.register(state["agents"], *seed)
        audit_log(
            state,
            actor="registry",
            action="session_seeded",
            outcome="OK",
            detail=f"Seeded {len(SEEDS)} local synthetic agents with Ed25519 keys.",
        )
        cur = c.execute("INSERT INTO sessions(body) VALUES(?)", (json.dumps(state),))
        _sync_normalized(c, cur.lastrowid, state)
        return state

    def fresh(self) -> dict:
        with closing(self._connect()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT body FROM sessions ORDER BY n DESC LIMIT 1").fetchone()
            if row and has_active_task(json.loads(row[0])):
                raise ValueError("Finish or stop the current run first.")
            return self._create_session(c)

    @contextmanager
    def edit(self):
        with closing(self._connect()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            n, body = c.execute(
                "SELECT n, body FROM sessions ORDER BY n DESC LIMIT 1"
            ).fetchone()
            state = ensure_defaults(json.loads(body))
            yield state
            ensure_defaults(state)
            c.execute("UPDATE sessions SET body=? WHERE n=?", (json.dumps(state), n))
            _sync_normalized(c, n, state)

    def read(self) -> dict:
        with closing(self._connect()) as c:
            row = c.execute("SELECT body FROM sessions ORDER BY n DESC LIMIT 1").fetchone()
            return ensure_defaults(json.loads(row[0]))

    def list_sessions(self) -> list[dict]:
        with closing(self._connect()) as c:
            rows = c.execute("SELECT n, body FROM sessions ORDER BY n DESC").fetchall()
            result = []
            for idx, (n, body) in enumerate(rows):
                s = ensure_defaults(json.loads(body))
                result.append(
                    {
                        "number": n,
                        "id": s["id"],
                        "current": idx == 0,
                        "created_at": s.get("created_at"),
                        "agent_count": len(s["agents"]),
                        "task_count": len(s["tasks"]),
                        "incident_count": len(s.get("incidents", [])),
                        "completed_tasks": sum(
                            1 for t in s["tasks"] if t["status"] == "COMPLETED"
                        ),
                    }
                )
            return result
