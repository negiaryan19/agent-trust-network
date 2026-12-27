export type RouteId =
  | "overview"
  | "judge"
  | "workspace"
  | "network"
  | "agents"
  | "attacks"
  | "audit";

export interface AgentProfile {
  id: string;
  name: string;
  owner: string;
  handler: string;
  endpoint: string;
  public: string;
  fingerprint: string;
  skill: "interpret" | "schedule" | "verify" | "review";
  capabilities?: string[];
  permissions: string[];
  scores: Record<string, number>;
  description: string;
  approved: boolean;
  quarantined: boolean;
  online: boolean;
  synthetic_seed?: boolean;
  external_key?: boolean;
  external_endpoint?: string | null;
  transport?: "local" | "http_external" | "external_unconnected" | string;
  trial_passed?: boolean;
  health_ok?: boolean;
  health_checked_at?: string | null;
  external_unavailable_reason?: string | null;
  key_version?: number;
  revoked_keys?: Array<{
    version: number;
    public_key: string;
    fingerprint: string;
    revoked_at: string;
    reason: string;
  }>;
  probation_capabilities?: string[];
  trial_evidence?: {
    passed: boolean;
    capability: string;
    checked_at: string;
    cases: Array<{
      case: string;
      passed: boolean;
      message_id: string;
      signature_prefix: string;
    }>;
  } | null;
  created_at?: string;
  completed_tasks?: number;
  failed_tasks?: number;
  verification_history?: Array<{
    task_id: string;
    artifact_id: string;
    verdict: string;
    detail: string;
    time: string;
  }>;
  security_events?: Array<{
    type: string;
    detail: string;
    time: string;
    task_id?: string;
    penalty?: number;
  }>;
  enrolment?: {
    body: Record<string, unknown>;
    signature: string;
  };
}

export interface AgentPassport extends AgentProfile {
  verification_status: string;
  availability: string;
  verification_passed: number;
  verification_failed: number;
  verification_success_rate: number | null;
  risk_status: string;
  recent_tasks: Array<{
    id: string;
    request: TaskRequest;
    status: string;
    roles: string[];
    attempt: number;
    updated_at?: string;
  }>;
  trust_events: TrustEvent[];
  security_incidents: SecurityIncident[];
  policy_min_score: number;
}

export interface TaskRequest {
  text: string;
  seats: number;
  allowed: string[];
}

export interface SignedEnvelope {
  body: {
    task: string;
    step: string;
    attempt: number;
    actor: string;
    input: string;
    message: string;
    output: Record<string, any>;
  };
  signature: string;
  received_at?: string;
}

export interface DiscoveryCandidate {
  id: string;
  name?: string;
  score: number;
  reasons: string[];
  status?: "selected" | "eligible" | "excluded";
  checks?: Record<string, boolean>;
}

export interface TaskEvent {
  id: string;
  title: string;
  detail: string;
  kind: "info" | "ok" | "warn";
  evidence?: any;
  time: string;
}

export interface RelayTask {
  id: string;
  request: TaskRequest;
  status:
    | "RUNNING"
    | "AWAITING_APPROVAL"
    | "COMPLETED"
    | "REJECTED"
    | "STOPPED"
    | "FAILED"
    | "NEEDS_CLARIFICATION";
  step: string;
  attempt: number;
  blocked: string[];
  events: TaskEvent[];
  artifacts: SignedEnvelope[];
  accepted: Record<string, SignedEnvelope>;
  proposal?: SignedEnvelope;
  manual: boolean;
  bad: boolean;
  assignment: {
    task: string;
    step: string;
    attempt: number;
    actor: string;
    input: string;
    message: string;
  } | null;
  final?: Record<string, any>;
  rejection_reason?: string;
  created_at?: string;
  updated_at?: string;
  stopped_at?: string | null;
}

export interface TrustEvent {
  id: string;
  agent_id: string;
  agent_name: string;
  capability: string;
  task_id: string;
  artifact_id: string;
  previous_score: number;
  delta: number;
  new_score: number;
  reason: string;
  event_key: string;
  created_at: string;
}

export interface AuditEvent {
  id: string;
  task_id: string | null;
  actor: string;
  action: string;
  permission: string | null;
  outcome: string;
  signature_status: string | null;
  evidence_reference: string | null;
  trust_impact: string | null;
  detail: string;
  scenario: string | null;
  timestamp: string;
}

export interface SecurityIncident {
  id: string;
  scenario_type: string;
  claimed_identity: string;
  verified_actor: string;
  attempted_action: string;
  response: string;
  outcome: string;
  reputation_impact: string;
  evidence_reference: string | null;
  created_at: string;
}

export interface ReviewAttempt {
  id: string;
  task_id: string;
  reviewer: string;
  author: string;
  artifact: string;
  text: string;
  decision: "ACCEPTED" | "REJECTED";
  reason: string | null;
  signature?: string;
  created_at: string;
}

export interface Catalogue {
  version: number;
  synthetic: boolean;
  day: string;
  policy: string;
  slots: string[];
  activities: Array<{ id: string; text: string; requires: string[] }>;
  rooms: Array<{ id: string; capacity: number; equipment: string[] }>;
  bookings: Array<{ id: string; room: string; slot: string }>;
  requests: Array<{ id: string; text: string; seats: number; allowed: string[] }>;
}

export interface AIStatus {
  mode: "offline" | "ai_enhanced";
  provider: string;
  model: string | null;
  label: string;
  note: string;
}

export interface RelayDashboard {
  session_id: string;
  ai_status: AIStatus;
  metrics: {
    total_agents: number;
    legitimate_agents: number;
    test_agents: number;
    available_agents: number;
    quarantined_agents: number;
    active_tasks: number;
    completed_tasks: number;
    total_tasks: number;
    verifications_total: number;
    verifications_passed: number;
    verification_success_rate: number | null;
    blocked_incidents: number;
    reviews_accepted: number;
    reviews_rejected: number;
  };
  policy: {
    min_score: number;
    reward: number;
    penalty: number;
    max_retries: number;
  };
  network_health: string;
  recent_trust_events: TrustEvent[];
  recent_tasks: Array<{
    id: string;
    request: TaskRequest;
    status: string;
    attempt: number;
    created_at?: string;
    updated_at?: string;
    final?: Record<string, any>;
  }>;
  recent_incidents: SecurityIncident[];
}

export interface JudgeStep {
  id: string;
  number: number;
  title: string;
  description: string;
  expected: string;
  actual: string;
  proof: string;
  trust_delta: string;
  status: "completed" | "in_progress" | "pending" | "attention";
  evidence_route: RouteId;
  evidence_ref: string | null;
  task_id: string | null;
}

export interface JudgeScorecard {
  verified_identities: number;
  total_identities: number;
  signatures_checked: number;
  signature_breakdown: string;
  attacks_contained: number;
  attacks_total: number;
  advanced_contained?: number;
  advanced_total?: number;
  total_attacks_contained?: number;
  blocked_incidents: number;
  fake_trust_gained: number;
  recovery_attempts: number;
  successful_recoveries: number;
  human_decisions: number;
  evidence_exported: boolean;
  evidence_exports_count: number;
  signed_bundle_ready: boolean;
  network_fingerprint?: string | null;
  verify_command?: string;
  evidence_status: string;
  evidence_note: string;
}

export interface JudgeStatus {
  session_id: string;
  completed_count: number;
  total_steps: number;
  percent_complete: number;
  current_step: number;
  ready_for_verdict: boolean;
  inspected_agents: string[];
  evidence_exports_count: number;
  normal_task_id: string | null;
  normal_task_status: string | null;
  bad_task_id: string | null;
  bad_task_status: string | null;
  steps: JudgeStep[];
  advanced_attacks?: {
    collusion: Record<string, any> | null;
    late_cheat: Record<string, any> | null;
    contained: number;
    total: number;
  };
  scorecard: JudgeScorecard;
}

export interface RelayState {
  id: string;
  agents: Record<string, AgentProfile>;
  tasks: RelayTask[];
  reports: Array<Record<string, any>>;
  reviews: Array<Record<string, any>>;
  review_attempts: ReviewAttempt[];
  trust_events: TrustEvent[];
  audit_events: AuditEvent[];
  incidents: SecurityIncident[];
  catalogue: Catalogue;
  ai_status: AIStatus;
  policy: {
    min_score: number;
    reward: number;
    penalty: number;
    max_retries: number;
    tools: Record<string, string>;
  };
  dashboard: RelayDashboard;
  judge: JudgeStatus;
}
