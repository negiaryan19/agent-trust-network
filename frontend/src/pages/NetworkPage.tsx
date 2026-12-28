import { useState } from "react";
import { AgentGraph } from "../components/AgentGraph";
import { api } from "../services/api";
import type { DiscoveryCandidate, RelayState, RelayTask } from "../types/relay";

export function NetworkPage({
  state,
  selectedTask,
  onSelectTask,
  onOpenPassport,
  onError,
}: {
  state: RelayState;
  selectedTask: RelayTask | null;
  onSelectTask: (id: string) => void;
  onOpenPassport: (id: string) => void;
  onError: (msg: string) => void;
}) {
  const [showTests, setShowTests] = useState(true);
  const [cap, setCap] = useState("schedule");
  const [minRep, setMinRep] = useState(state.policy.min_score);
  const [allowProxy, setAllowProxy] = useState(false);
  const [result, setResult] = useState<{
    selected: string | null;
    candidates: DiscoveryCandidate[];
  } | null>(null);

  const runSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.discoverySearch({
        required_capability: cap,
        minimum_reputation: minRep,
        allow_proxy: allowProxy,
      });
      setResult(res);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Discovery query failed");
    }
  };

  return (
    <div className="space-y-5">
      <div className="page-intro"><div><p className="eyebrow">LIVE COLLABORATION</p><h2>See how the work connects.</h2><p>Explore signed handoffs, independent checks, and automatic recovery.</p></div></div>
    <div className="grid xl:grid-cols-[minmax(0,1fr)_330px] gap-5 items-start">
      <section className="bg-white border border-[#E4E7EC] rounded-xl overflow-hidden shadow-xs">
        <div className="px-5 py-4 border-b border-[#E4E7EC] flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[15px] font-bold text-[#101828]">
              Collaboration map
            </h2>
            <p className="text-xs text-[#667085]">
              {selectedTask
                ? `Showing actual handoffs from task ${selectedTask.id.slice(0, 10)} (${selectedTask.status})`
                : "Baseline topology — run a task to inspect real signed handoffs"}
            </p>
          </div>
          <div className="flex items-center gap-2.5 flex-wrap">
            {state.tasks.length > 0 && (
              <select
                value={selectedTask?.id || ""}
                onChange={(e) => onSelectTask(e.target.value)}
                aria-label="Select task run"
                className="rounded-lg border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs"
              >
                {state.tasks.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.request.text.slice(0, 22)}
                    {t.bad ? " [bad-work]" : ""} · {t.status}
                  </option>
                ))}
              </select>
            )}
            <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] text-xs font-semibold text-[#475467] cursor-pointer">
              <input
                type="checkbox"
                checked={showTests}
                onChange={(e) => setShowTests(e.target.checked)}
                className="accent-indigo-600"
              />
              Show test identities
            </label>
          </div>
        </div>
        <AgentGraph
          state={state}
          task={selectedTask}
          showTests={showTests}
          onSelectAgent={onOpenPassport}
        />
        <div className="px-5 py-3 border-t border-[#E4E7EC] bg-white flex flex-wrap gap-4 text-xs text-[#475467]">
          <Legend color="#2563EB" label="Available" />
          <Legend color="#059669" label="Verified handoff / completion" />
          <Legend color="#D97706" label="Running / recovery retry" />
          <Legend color="#DC2626" label="Rejected / quarantined / low trust" />
          <Legend color="#98A2B3" label="Offline" />
        </div>
      </section>

      <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs">
        <h3 className="text-[15px] font-bold text-[#101828]">Discovery Sandbox</h3>
        <p className="text-xs text-[#667085] mb-4">
          Query the live filtering and ranking engine
        </p>
        <form onSubmit={runSearch} className="space-y-3">
          <div>
            <label className="block text-xs font-semibold text-[#475467] mb-1">
              Required Capability
            </label>
            <select
              aria-label="Required capability"
              value={cap}
              onChange={(e) => setCap(e.target.value)}
              className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-xs"
            >
              <option value="schedule">schedule (read_calendar)</option>
              <option value="interpret">interpret (read_catalogue)</option>
              <option value="verify">verify (audit_proposal)</option>
              <option value="review">review (comment)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#475467] mb-1">
              Minimum Trust Score
            </label>
            <input
              aria-label="Minimum trust score"
              type="number"
              min={0}
              max={100}
              value={minRep}
              onChange={(e) => setMinRep(Number(e.target.value))}
              className="w-full rounded-lg border border-[#D0D5DD] px-3 py-2 text-xs tabular-nums"
            />
          </div>
          <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#475467] cursor-pointer">
            <input
              type="checkbox"
              checked={allowProxy}
              onChange={(e) => setAllowProxy(e.target.checked)}
              className="accent-indigo-600"
            />
            Include Proxy (bad-work test)
          </label>
          <button
            type="submit"
            className="w-full py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
          >
            Run Discovery Query
          </button>
        </form>

        {result ? (
          <div className="mt-4 space-y-2">
            <div className="flex justify-between text-xs pb-2 border-b border-[#E4E7EC]">
              <span className="text-[#667085]">Selected Winner</span>
              <strong>
                {result.selected
                  ? state.agents[result.selected]?.name || result.selected
                  : "None eligible"}
              </strong>
            </div>
            {result.candidates
              .filter((c) => !c.reasons.includes("different capability"))
              .map((c) => (
                <div
                  key={c.id}
                  className={`p-2 rounded-lg border text-xs ${
                    c.status === "selected"
                      ? "bg-emerald-50 border-emerald-200"
                      : c.status === "eligible"
                        ? "bg-[#F9FAFB] border-[#E4E7EC]"
                        : "bg-red-50 border-red-200"
                  }`}
                >
                  <div className="flex justify-between">
                    <strong>{c.name || c.id}</strong>
                    <span className="font-mono font-semibold">{c.score}</span>
                  </div>
                  <div className="text-[11px] text-[#475467] mt-0.5">
                    {c.reasons.join(", ") ||
                      (c.status === "selected" ? "Selected (rank #1)" : "Eligible backup")}
                  </div>
                </div>
              ))}
          </div>
        ) : (
          <p className="text-xs text-[#667085] mt-4">
            Click any graph node to inspect its Trust Passport.
          </p>
        )}
      </section>
    </div>
    </div>
  );
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="w-2.5 h-2.5 rounded-sm" style={{ background: color }} />
      {label}
    </span>
  );
}
