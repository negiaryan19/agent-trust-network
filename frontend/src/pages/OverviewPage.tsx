import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Gauge,
  ShieldAlert,
  ShieldCheck,
  Users,
} from "lucide-react";
import { motion } from "motion/react";
import { useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { TrustDeltaChart } from "../components/TrustDeltaChart";
import { api } from "../services/api";
import type { RelayState, RouteId } from "../types/relay";

export function OverviewPage({
  state,
  onNavigate,
  onOpenSamples,
  onOpenTask,
  onLaunchNatural,
  onRunScenario,
  onError,
}: {
  state: RelayState;
  onNavigate: (r: RouteId) => void;
  onOpenSamples: () => void;
  onOpenTask: (taskId: string) => void;
  onLaunchNatural: (text: string) => void;
  onRunScenario: (name: "impersonation" | "fake-reviews" | "bad-work") => void;
  onError: (msg: string) => void;
}) {
  const [nlText, setNlText] = useState(
    "Arrange a robotics workshop for 30 students on Monday between 9 AM and 11 AM. We require robotics equipment and an available laboratory."
  );
  const [preview, setPreview] = useState<any>(null);

  const d = state.dashboard;
  const m = d.metrics;
  const ai = state.ai_status;
  const hasActive = state.tasks.some(
    (t) => t.status === "RUNNING" || t.status === "AWAITING_APPROVAL"
  );

  const handlePreview = async () => {
    try {
      const res = await api.parseRequest(nlText);
      setPreview(res);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to parse request");
    }
  };

  return (
    <div className="space-y-5">
      <div className="grid lg:grid-cols-[1.5fr_1fr] gap-5">
        <section className="bg-gradient-to-b from-white to-[#F8FAFF] border border-[#E4E7EC] rounded-2xl p-6 shadow-xs">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-indigo-600 mb-1">
            Real-World Demo · School Resource Coordination
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-[#101828] mb-1.5">
            Trust is earned through verified work.
          </h2>
          <p className="text-[13.5px] text-[#475467] mb-4 max-w-2xl">
            Enter a natural-language workshop request. Relay automatically discovers verified agents, executes signed handoffs, independently audits constraints, and pauses for human approval.
          </p>
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              onLaunchNatural(nlText);
            }}
          >
            <div>
              <label
                htmlFor="ov-nl-input"
                className="block text-xs font-semibold text-[#475467] mb-1.5"
              >
                Teacher Request
              </label>
              <textarea
                id="ov-nl-input"
                rows={3}
                maxLength={400}
                value={nlText}
                onChange={(e) => setNlText(e.target.value)}
                className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-[13.5px]"
              />
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="submit"
                disabled={hasActive}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
              >
                Launch Collaborating Agents
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={handlePreview}
                className="px-3.5 py-2 rounded-lg border border-[#E4E7EC] bg-white text-xs font-semibold text-[#475467] hover:bg-[#F9FAFB]"
              >
                Preview Intent Extraction
              </button>
              <button
                type="button"
                onClick={onOpenSamples}
                className="px-3.5 py-2 rounded-lg border border-[#E4E7EC] bg-white text-xs font-semibold text-[#475467] hover:bg-[#F9FAFB]"
              >
                7 Sample Cases
              </button>
            </div>
            {preview && (
              <div className="p-3 rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] text-xs">
                <strong>Parsed ({preview.extracted.mode}):</strong> Activity:{" "}
                <span className="font-mono">
                  {preview.scout_match.activity || preview.scout_match.status}
                </span>{" "}
                · Seats: <strong>{preview.extracted.seats}</strong> · Slots:{" "}
                <span className="font-mono">
                  {preview.extracted.allowed.length
                    ? preview.extracted.allowed.join(", ")
                    : "none (needs clarification)"}
                </span>
              </div>
            )}
          </form>
        </section>

        <section className="bg-white border border-[#E4E7EC] rounded-2xl p-6 shadow-xs flex flex-col justify-between gap-4">
          <div>
            <div className="flex items-center justify-between gap-2 mb-2">
              <h3 className="text-[15px] font-bold text-[#101828]">
                Execution Mode &amp; Health
              </h3>
              <StatusBadge
                status={d.network_health === "Healthy" ? "VERIFIED" : "WATCH"}
              />
            </div>
            <p className="text-xs font-semibold text-[#475467] mb-1.5">{ai.label}</p>
            <p className="text-[12.5px] text-[#667085]">{ai.note}</p>
          </div>
          <div className="divide-y divide-[#E4E7EC] text-[12.5px]">
            <KV label="Trust threshold (MIN_SCORE)" value={String(state.policy.min_score)} />
            <KV
              label="Verified approval reward"
              value={`+${state.policy.reward}`}
              cls="text-emerald-700"
            />
            <KV
              label="Bad-work penalty"
              value={`-${state.policy.penalty}`}
              cls="text-red-700"
            />
            <KV label="Auto-recovery retries" value={String(state.policy.max_retries)} />
          </div>
        </section>
      </div>

      <section className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3.5">
        <KPI label="Registered Agents" value={m.total_agents} sub={`${m.legitimate_agents} legitimate · ${m.test_agents} test`} icon={Users} accent="border-t-slate-400" onClick={() => onNavigate("agents")} />
        <KPI label="Available Now" value={m.available_agents} sub={`${m.quarantined_agents} quarantined`} cls="text-blue-600" icon={Activity} accent="border-t-blue-500" onClick={() => onNavigate("agents")} />
        <KPI label="Active Tasks" value={m.active_tasks} sub={`${m.total_tasks} total in session`} cls="text-indigo-600" icon={Gauge} accent="border-t-indigo-500" onClick={() => onNavigate("workspace")} />
        <KPI label="Completed Tasks" value={m.completed_tasks} sub="Human-approved outputs" cls="text-emerald-600" icon={CheckCircle2} accent="border-t-emerald-500" onClick={() => onNavigate("workspace")} />
        <KPI
          label="Verification Rate"
          value={m.verification_success_rate === null ? "—" : `${m.verification_success_rate}%`}
          sub={`${m.verifications_passed} / ${m.verifications_total} audits passed`}
          icon={ShieldCheck}
          accent="border-t-emerald-600"
          onClick={() => onNavigate("audit")}
        />
        <KPI
          label="Blocked Incidents"
          value={m.blocked_incidents}
          sub={`${m.reviews_rejected} fake reviews blocked`}
          cls={m.blocked_incidents > 0 ? "text-red-600" : ""}
          icon={ShieldAlert}
          accent="border-t-red-500"
          onClick={() => onNavigate("attacks")}
        />
      </section>

      <div className="grid lg:grid-cols-[1.25fr_1fr] gap-5">
        <section className="min-w-0 bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="text-[15px] font-bold text-[#101828]">
                Recent Task Activity
              </h2>
              <p className="text-xs text-[#667085]">
                Persisted in SQLite across page refreshes
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("workspace")}
              className="text-xs font-semibold text-indigo-600 hover:underline"
            >
              Open Workspace →
            </button>
          </div>
          {d.recent_tasks.length ? (
            <div className="divide-y divide-[#E4E7EC]">
              {d.recent_tasks.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => onOpenTask(t.id)}
                  className="w-full min-w-0 py-2.5 flex items-center gap-3 hover:bg-[#F9FAFB] rounded-lg px-2 text-left"
                >
                  <span className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-700 font-bold text-xs grid place-items-center shrink-0">
                    {t.attempt}
                  </span>
                  <span className="flex-1 min-w-0">
                    <strong className="block text-[13px] truncate text-[#101828]">
                      {t.request.text}
                    </strong>
                    <span className="text-[11.5px] text-[#667085]">
                      {t.request.seats} seats · {t.request.allowed.join(", ")}
                      {t.final?.room ? ` · Lab ${t.final.room} @ ${t.final.slot}` : ""}
                    </span>
                  </span>
                  <StatusBadge status={t.status} />
                </button>
              ))}
            </div>
          ) : (
            <div className="py-10 text-center">
              <p className="text-sm text-[#667085] mb-3">
                No tasks executed yet in this session.
              </p>
              <button
                type="button"
                onClick={() => onNavigate("workspace")}
                className="px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
              >
                Go to Task Workspace
              </button>
            </div>
          )}
        </section>

        <section className="min-w-0 bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs">
          <div className="flex items-center justify-between mb-2">
            <div>
              <h2 className="text-[15px] font-bold text-[#101828]">
                Reputation Delta History
              </h2>
              <p className="text-xs text-[#667085]">
                Verified rewards and audit penalties (Recharts)
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("audit")}
              className="text-xs font-semibold text-indigo-600 hover:underline"
            >
              View Ledger →
            </button>
          </div>
          <TrustDeltaChart events={state.trust_events} />
        </section>
      </div>

      <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs">
        <div className="flex items-center justify-between gap-3 mb-3 flex-wrap">
          <div>
            <h2 className="text-[15px] font-bold text-[#101828]">
              Mandatory Security Demonstrations
            </h2>
            <p className="text-xs text-[#667085]">
              Run live defensive verification scenarios against local synthetic identities
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("attacks")}
            className="text-xs font-semibold text-indigo-600 hover:underline"
          >
            Open Attack Lab →
          </button>
        </div>
        <div className="grid md:grid-cols-3 gap-3">
          <AttackShortcut
            index="01"
            title="Identity Impersonation"
            desc="Copy signs as Scout; Ed25519 verifier rejects."
            done={Boolean(state.reports.find((r) => r.scenario === "impersonation"))}
            statusLabel={
              state.reports.find((r) => r.scenario === "impersonation")
                ? "Blocked"
                : "Ready"
            }
            onClick={() => onRunScenario("impersonation")}
          />
          <AttackShortcut
            index="02"
            title="Fake Reviews (3 Outsiders)"
            desc="Peer 1–3 praise without participating; +0 pts."
            done={Boolean(state.reports.find((r) => r.scenario === "fake-reviews"))}
            statusLabel={
              state.reports.find((r) => r.scenario === "fake-reviews")
                ? "0/3 Accepted"
                : "Ready"
            }
            onClick={() => onRunScenario("fake-reviews")}
          />
          <AttackShortcut
            index="03"
            title="Bad Work + Auto Recovery"
            desc="Proxy triggers BK-17; Planner recovers Lab B."
            done={Boolean(state.tasks.find((t) => t.bad && t.attempt > 1))}
            disabled={hasActive}
            statusLabel={
              state.tasks.find((t) => t.bad && t.attempt > 1)
                ? "Recovered"
                : "Ready"
            }
            onClick={() => onRunScenario("bad-work")}
          />
        </div>
      </section>
    </div>
  );
}

function AttackShortcut({
  index,
  title,
  desc,
  done,
  statusLabel,
  disabled,
  onClick,
}: {
  index: string;
  title: string;
  desc: string;
  done: boolean;
  statusLabel: string;
  disabled?: boolean;
  onClick: () => void;
}) {
  return (
    <motion.button
      type="button"
      whileHover={disabled ? undefined : { y: -2 }}
      transition={{ duration: 0.14 }}
      disabled={disabled}
      onClick={onClick}
      className="p-4 rounded-xl border border-[#E4E7EC] bg-[#FAFBFD] hover:bg-white hover:border-indigo-300 hover:shadow-sm text-left transition disabled:opacity-45 flex flex-col gap-1.5"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-[10.5px] font-bold text-red-600 bg-red-50 border border-red-200 px-2 py-0.5 rounded-full">
          ATTACK {index}
        </span>
        <StatusBadge status={done ? "BLOCKED" : "READY"} />
      </div>
      <strong className="text-[13.5px] text-[#101828] mt-1">{title}</strong>
      <span className="text-xs text-[#667085]">{desc}</span>
      <span className="mt-1 text-[11.5px] font-semibold text-indigo-600">
        {done ? `${statusLabel} · Run again →` : "Run scenario →"}
      </span>
    </motion.button>
  );
}

function KPI({
  label,
  value,
  sub,
  cls = "",
  accent = "border-t-indigo-500",
  icon: Icon,
  onClick,
}: {
  label: string;
  value: string | number;
  sub: string;
  cls?: string;
  accent?: string;
  icon: typeof Users;
  onClick?: () => void;
}) {
  return (
    <motion.button
      type="button"
      whileHover={{ y: -2 }}
      transition={{ duration: 0.14 }}
      onClick={onClick}
      className={`text-left bg-white border border-[#E4E7EC] border-t-2 ${accent} rounded-xl p-4 shadow-xs hover:shadow-sm hover:border-[#D0D5DD] transition`}
    >
      <div className="flex items-center justify-between gap-2 mb-1.5">
        <span className="text-xs font-medium text-[#667085]">{label}</span>
        <Icon className="w-3.5 h-3.5 text-[#98A2B3] shrink-0" />
      </div>
      <div className={`text-[26px] font-bold tracking-tight tabular-nums leading-tight ${cls}`}>
        {value}
      </div>
      <div className="text-[11px] text-[#667085] mt-1">{sub}</div>
    </motion.button>
  );
}

function KV({
  label,
  value,
  cls = "",
}: {
  label: string;
  value: string;
  cls?: string;
}) {
  return (
    <div className="py-2 flex items-center justify-between gap-2">
      <span className="text-[#667085]">{label}</span>
      <strong className={`font-mono tabular-nums ${cls}`}>{value}</strong>
    </div>
  );
}
