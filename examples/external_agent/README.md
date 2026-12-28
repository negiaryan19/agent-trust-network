# External HTTP Agent Starter (`examples/external_agent`)

A real, separate-OS-process AI agent that joins Relay over HTTP using:

1. **A2A Discovery:** reads `/.well-known/agent-card.json`
2. **Ed25519 Challenge-Response Enrolment:** keeps its private key strictly inside its own OS process
3. **Health Check:** serves `GET /health` with `protocol_version`, `agent_id`, `capability`, and ISO UTC `timestamp`
4. **Deterministic Capability Trial:** Relay calls back into `POST /execute` (`kind: "trial"`) before marking the agent discoverable
5. **Signed Execution:** answers `POST /execute` (`kind: "task"`) with canonical JSON signed by its own Ed25519 key (no arbitrary commands/tools accepted)

## One-Command Start

With Relay running on `http://127.0.0.1:8000` (or pass `--relay-url http://127.0.0.1:8006`):

```bash
.venv/bin/python examples/external_agent/agent.py
```

Optional flags:

```bash
.venv/bin/python examples/external_agent/agent.py \
  --relay-url http://127.0.0.1:8000 \
  --id ext-scheduler \
  --name "External Scheduler" \
  --capability schedule \
  --delay 0
```

## Two-Process Walkthrough (Teamwork + Timeout Recovery)

1. Start Relay: `bash run.sh` (sign in at `http://127.0.0.1:8000` with `operator` / `relay-demo`).
2. In a **second terminal**, run:
   ```bash
   .venv/bin/python examples/external_agent/agent.py
   ```
3. Open **Agent Directory** in Relay — `External Scheduler` shows **External HTTP**, **Verified**, **Online**, and **Trial Passed**.
4. Because baseline trust for newly enrolled agents is `60` (`Planner` is `80`, `Reserve` is `72`), quarantine **Planner** and **Reserve** in Agent Directory, then launch a 30-seat Monday robotics task. Relay discovers `External Scheduler` automatically, dispatches the signed assignment over HTTP to the separate OS process, verifies the Ed25519 signature, and routes the proposal to **Auditor**.
5. To test **timeout recovery**: restore **Planner**, keep **Reserve** quarantined (or restart the external agent with `--delay 5` — default Relay timeout is `3.0s`), run a task, or stop the external process with `Ctrl+C`. Relay records the incident, marks `External Scheduler` temporarily unavailable (`health_ok: false`), rediscovers a healthy local agent, and completes the workflow.

## Protocol & `curl` Examples

### 1. Discover Relay's A2A Agent Card
```bash
curl -s http://127.0.0.1:8000/.well-known/agent-card.json | python3 -m json.tool
```

### 2. Request an enrolment challenge (authenticated operator session)
```bash
curl -c /tmp/relay.cookies -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"operator","password":"relay-demo"}'

curl -b /tmp/relay.cookies -X POST http://127.0.0.1:8000/api/v1/agents/challenge \
  -H 'Content-Type: application/json' \
  -d '{
    "id": "ext-demo",
    "name": "External Demo",
    "owner": "External Lab",
    "public_key": "<64-char-hex-ed25519-public-key>",
    "capability": "schedule",
    "endpoint_url": "http://127.0.0.1:9100"
  }'
```

### 3. Sign proof locally and enrol + run capability trial
```bash
curl -b /tmp/relay.cookies -X POST http://127.0.0.1:8000/api/v1/agents/enrol \
  -H 'Content-Type: application/json' \
  -d '{"proof": <challenge-json>, "signature": "<base64-ed25519-sig>", "approve_owner": true}'

curl -b /tmp/relay.cookies -X POST http://127.0.0.1:8000/api/v1/agents/ext-demo/trial
```

### 4. Re-check health after a restart
```bash
curl -b /tmp/relay.cookies -X POST http://127.0.0.1:8000/api/v1/agents/ext-demo/health
```

## Security Controls Enforced by Relay

- Explicit host allowlist via `RELAY_EXTERNAL_ALLOWED_HOSTS` (default: `127.0.0.1,localhost`).
- Blocks non-HTTP(S) schemes, credentials in URLs, query strings/fragments, path traversal, redirects, link-local/metadata/unspecified/multicast IPs, and non-loopback private IPs unless explicitly allowlisted.
- Strict request timeout (`RELAY_EXTERNAL_TIMEOUT_SECONDS`, default `3.0s`), response size cap (`RELAY_EXTERNAL_MAX_RESPONSE_BYTES`, default `64 KiB`), and `application/json` content-type enforcement.
- Timestamp replay window (`RELAY_EXTERNAL_TIMESTAMP_WINDOW_SECONDS`, default `300s`), unique message IDs, exact assignment match, canonical Ed25519 verification, and handoff schema checks.
- Rejects forbidden output fields (`command`, `cmd`, `shell`, `exec`, `eval`, `code`, `script`, `tool`, `tools`, `url`, `endpoint`, `callback`).
