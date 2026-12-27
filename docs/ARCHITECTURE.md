# Relay Architecture

## 1. System Architecture (Modular Monolith)

```mermaid
flowchart LR
    UI["React Console<br/>(frontend/ · Vite · Tailwind · React Flow · Recharts · Motion)"] -->|REST / JSON| API["FastAPI App<br/>(backend/app/main.py + routes/)"]
    API --> AI["Dual-Mode Parser<br/>(backend/app/ai/)"]
    API --> ORCH["Task Orchestrator<br/>(backend/app/core/orchestrator.py)"]
    API --> SCEN["Attack Scenarios<br/>(backend/app/scenarios/)"]
    ORCH --> DISC["Discovery Engine<br/>(backend/app/core/discovery.py)"]
    ORCH --> REG["Ed25519 Registry<br/>(backend/app/identity/)"]
    ORCH --> AGENTS["Independent Handlers<br/>(backend/app/agents/)<br/>Scout · Planner · Reserve · Auditor · Proxy"]
    SCEN --> REG
    SCEN --> ORCH
    ORCH --> DB["SQLite Store<br/>(backend/app/database.py)<br/>sessions + 10 normalized tables"]
    AGENTS -.->|read-only snapshot| DATA["data/*.json"]
    REG -.->|0600 key files| KEYS[".relay/*.key"]
```

> Agents are independently registered handlers with distinct Ed25519 keys, permissions, and capabilities, running inside a single local Python process for reproducible hackathon evaluation.

## 2. Challenge-Response Registration

```mermaid
sequenceDiagram
    participant Op as Local Operator
    participant Reg as Registry (identity/registration.py)
    participant Agent as New Agent Keypair
    participant DB as SQLite Store

    Agent->>Reg: Submit profile + Ed25519 public key
    Reg-->>Agent: One-time challenge nonce + profile digest
    Agent->>Reg: Signed proof-of-possession (Ed25519)
    Reg->>Reg: Verify nonce unused, ID unbound, signature valid
    Op->>Reg: Approve owner-to-agent binding
    Reg->>DB: Persist public profile + policy trust (60)
    Note over Reg,DB: Private keys never leave .relay/ or appear in API responses
```

## 3. Automatic Capability Discovery

```mermaid
flowchart TD
    REQ["Capability Request<br/>(e.g. schedule, min_score=60)"] --> LOOP["Evaluate Registered Agents"]
    LOOP --> F1{"Identity verified<br/>& owner approved?"}
    F1 -->|No| EX["Exclude + Record Reason"]
    F1 -->|Yes| F2{"Declared capability &<br/>required permission?"}
    F2 -->|No| EX
    F2 -->|Yes| F3{"Online, local signing ready,<br/>not quarantined, not self-verify?"}
    F3 -->|No| EX
    F3 -->|Yes| F4{"Capability trust<br/>>= MIN_SCORE (60)?"}
    F4 -->|No| EX
    F4 -->|Yes| EL["Eligible Pool"]
    EL --> RANK["Sort: score DESC, agent_id ASC"]
    RANK --> WIN["Selected Winner + Full Candidate Explanation"]
```

## 4. Normal 3-Agent Collaboration

```mermaid
sequenceDiagram
    participant H as Human Operator
    participant O as Orchestrator
    participant S as Scout (interpret)
    participant P as Planner (schedule)
    participant A as Auditor (verify)
    participant T as Trust Engine

    H->>O: Submit robotics workshop (30 seats, 09:00/10:00)
    O->>S: Discover & dispatch signed assignment
    S-->>O: Signed structured spec (robotics, robot_kits, next=schedule)
    O->>O: Verify Ed25519 signature, nonce, assignment, handoff schema
    O->>P: Discover & dispatch signed assignment
    P-->>O: Signed proposal (Lab B @ 09:00, next=verify)
    O->>A: Discover (excluding Planner) & dispatch independent audit
    A->>A: Re-read original request + data/*.json (own TF-IDF + enumeration)
    A-->>O: Signed verdict (valid=true, 5/5 checks passed)
    O->>H: AWAITING_APPROVAL
    H->>O: Approve Recommendation
    O->>T: Idempotent +5 per contributing capability
    O->>H: COMPLETED (final = Lab B @ 09:00)
```

## 5. Evidence-Based Trust Update (Idempotent)

```mermaid
flowchart LR
    EVT["Verified Outcome"] --> TYPE{"Event Type?"}
    TYPE -->|Human-approved work| REW["+5 to contributing capability"]
    TYPE -->|Audit rejected bad work| PEN["-30 to scheduling capability"]
    TYPE -->|Impersonation / Fake review| NO["0 change (message rejected)"]
    TYPE -->|Valid review| NO2["0 change (evidence recorded)"]
    REW --> KEY{"Unique event_key<br/>(task:actor:skill:kind)?"}
    PEN --> KEY
    KEY -->|Already exists| SKIP["No-op (idempotent)"]
    KEY -->|New| CLAMP["Clamp [0, 100] & write<br/>trust_events + audit_events"]
```

## 6. Bad-Work Detection & Automatic Recovery

```mermaid
flowchart TD
    S["Scout interprets request"] --> D1["Discovery (Proxy online, alt-proxy ties at 85)"]
    D1 --> PX["Proxy signs Lab A @ 09:00<br/>(Ed25519 signature VALID)"]
    PX --> AU1["Auditor checks approved calendar"]
    AU1 -->|Detects conflict BK-17| REJ["Proposal REJECTED & preserved as evidence"]
    REJ --> PEN["Trust penalty: Proxy 85 -> 55<br/>(below MIN_SCORE 60)"]
    PEN --> CHK{"attempt <= MAX_RETRIES (1)?"}
    CHK -->|No| FAIL["FAILED · Human intervention required"]
    CHK -->|Yes| EXCL["Exclude Proxy · attempt = 2"]
    EXCL --> D2["Rediscover scheduler -> Planner selected"]
    D2 --> PL["Planner proposes Lab B @ 09:00"]
    AU2["Auditor verifies 5/5 checks PASSED"]
    PL --> AU2
    AU2 --> WAIT["AWAITING_APPROVAL (Human decides)"]
```

## 7. Human Stop & Quarantine Control

```mermaid
stateDiagram-v2
    [*] --> RUNNING: Task Created
    RUNNING --> NEEDS_CLARIFICATION: Ambiguous / Unknown Activity
    RUNNING --> AWAITING_APPROVAL: Auditor Passed
    RUNNING --> FAILED: No Eligible Agent / Retry Limit
    RUNNING --> STOPPED: Human Stop / Quarantine Active Contributor
    AWAITING_APPROVAL --> COMPLETED: Human Approve (+5 once)
    AWAITING_APPROVAL --> REJECTED: Human Reject (reason required)
    AWAITING_APPROVAL --> STOPPED: Human Stop / Quarantine Contributor
    STOPPED --> STOPPED: Late Worker Result Discarded
```
