import type {
  AgentPassport,
  AgentProfile,
  DiscoveryCandidate,
  JudgeStatus,
  RelayState,
  RelayTask,
} from "../types/relay";

export interface AuthStatus {
  enabled: boolean;
  authenticated: boolean;
  username: string | null;
  demo_mode: boolean;
  public_demo_mode?: boolean;
  guest_session?: boolean;
  session_hours: number;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, init);
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const detail = (data as any)?.detail;
    const msg =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail[0]?.msg || "Validation failed"
          : "Request failed";
    if (
      resp.status === 401 &&
      path !== "/api/v1/auth/login" &&
      path !== "/api/v1/auth/status"
    ) {
      window.dispatchEvent(new CustomEvent("relay:unauthorized"));
    }
    throw new Error(msg);
  }
  return data as T;
}

function post<T>(path: string, body: unknown = {}): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export const api = {
  authStatus: () => request<AuthStatus>("/api/v1/auth/status"),
  login: (username: string, password: string) =>
    post<AuthStatus>("/api/v1/auth/login", { username, password }),
  startGuestDemo: () => post<AuthStatus>("/api/v1/demo/start"),
  logout: () => post<AuthStatus>("/api/v1/auth/logout"),
  getState: () => request<RelayState>("/api/state"),
  getPassport: (agentId: string) =>
    request<AgentPassport>(`/api/v1/agents/${encodeURIComponent(agentId)}`),
  registerAgent: (body: {
    name: string;
    owner: string;
    capability: string;
    description: string | null;
  }) => post<AgentProfile>("/api/v1/agents/register", body),
  setQuarantine: (agentId: string, blocked: boolean) =>
    post<AgentPassport>(`/api/v1/agents/${encodeURIComponent(agentId)}/quarantine`, {
      blocked,
    }),
  runExternalTrial: (agentId: string) =>
    post<{ agent: AgentPassport; trial: Record<string, any> }>(
      `/api/v1/agents/${encodeURIComponent(agentId)}/trial`
    ),
  checkExternalHealth: (agentId: string) =>
    post<{ agent: AgentPassport; health: Record<string, any> }>(
      `/api/v1/agents/${encodeURIComponent(agentId)}/health`
    ),
  rotateAgentKey: (agentId: string) =>
    post<{ agent: AgentPassport; revoked: Record<string, any> }>(
      `/api/v1/agents/${encodeURIComponent(agentId)}/rotate-key`
    ),
  createTask: (body: {
    text: string;
    seats: number;
    allowed: string[];
    manual: boolean;
  }) => post<RelayTask>("/api/v1/tasks", body),
  createNaturalTask: (body: { request: string; manual?: boolean }) =>
    post<RelayTask>("/api/v1/tasks", body),
  parseRequest: (text: string) =>
    post<{
      extracted: {
        text: string;
        seats: number;
        allowed: string[];
        day: string;
        mode: string;
        needs_clarification?: boolean;
        clarification_reason?: string | null;
      };
      scout_match: { activity?: string; status?: string; reason?: string };
    }>("/api/v1/parse", { text }),
  stepTask: (taskId: string) => post<RelayTask>(`/api/v1/tasks/${taskId}/step`),
  approveTask: (taskId: string, reason = "Approved by operator") =>
    post<RelayTask>(`/api/v1/tasks/${taskId}/approve`, { reason }),
  rejectTask: (taskId: string, reason: string) =>
    post<RelayTask>(`/api/v1/tasks/${taskId}/reject`, { reason }),
  stopTask: (taskId: string, reason = "Stopped by operator") =>
    post<RelayTask>(`/api/v1/tasks/${taskId}/stop`, { reason }),
  runScenario: (
    name: "impersonation" | "fake-reviews" | "valid-review" | "bad-work" | "collusion" | "late-cheat"
  ) => post<Record<string, any>>(`/api/v1/scenarios/${name}`),
  submitReview: (body: {
    task_id: string;
    reviewer_id: string;
    author_id: string;
    artifact_id: string;
    text: string;
  }) =>
    post<{ result: string; accepted: boolean; delta: number }>(
      "/api/v1/reviews",
      body
    ),
  discoverySearch: (body: {
    required_capability: string;
    minimum_reputation: number;
    allow_proxy: boolean;
  }) =>
    post<{
      selected: string | null;
      candidates: DiscoveryCandidate[];
      ranking_rule: string;
    }>("/api/v1/discovery/search", body),
  getJudgeStatus: () => request<JudgeStatus>("/api/v1/judge"),
  recordJudgeInspect: (agentId: string) =>
    post<JudgeStatus>("/api/v1/judge/inspect", { agent_id: agentId }),
  recordJudgeExport: () => post<JudgeStatus>("/api/v1/judge/evidence-export"),
  freshSession: () => post<{ id: string }>("/api/v1/sessions"),
};
