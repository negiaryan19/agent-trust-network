import { Plus } from "lucide-react";
import { useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import type { RelayState } from "../types/relay";

function isAvailable(a: RelayState["agents"][string]): boolean {
  if (a.quarantined || !a.online || a.handler === "fault") return false;
  if (a.external_key) {
    return Boolean(a.external_endpoint && a.trial_passed && a.health_ok);
  }
  return true;
}

export function AgentsPage({
  state,
  onOpenRegister,
  onOpenPassport,
  onToggleQuarantine,
}: {
  state: RelayState;
  onOpenRegister: () => void;
  onOpenPassport: (id: string) => void;
  onToggleQuarantine: (id: string, blocked: boolean, name: string) => void;
}) {
  const [search, setSearch] = useState("");
  const [cap, setCap] = useState("");
  const [avail, setAvail] = useState("");
  const [minTrust, setMinTrust] = useState(0);
  const minScore = state.policy.min_score;

  const filtered = Object.values(state.agents).filter((a) => {
    if (cap && !(a.capabilities || [a.skill]).includes(cap)) return false;
    if (avail === "online" && !isAvailable(a)) return false;
    if (avail === "quarantined" && !a.quarantined) return false;
    if (avail === "offline" && (a.quarantined || isAvailable(a))) return false;
    if ((a.scores[a.skill] ?? 0) < minTrust) return false;
    if (search) {
      const hay = `${a.name} ${a.id} ${a.owner} ${a.skill} ${a.description}`.toLowerCase();
      if (!hay.includes(search.toLowerCase())) return false;
    }
    return true;
  });

  return (
    <div className="space-y-4">
      <div className="page-intro"><div><p className="eyebrow">THE PEOPLE BEHIND THE AGENTS</p><h2>Meet your network.</h2><p>Every identity has an owner. Every reputation has evidence.</p></div><span className="session-label">{filtered.length} of {Object.keys(state.agents).length} agents</span></div>
      <section className="bg-white border border-[#E4E7EC] rounded-xl p-4 shadow-xs flex flex-wrap gap-2.5 items-center">
        <input
          type="search"
          aria-label="Search agents"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search name, ID, owner…"
          className="rounded-lg border border-[#D0D5DD] px-3 py-2 text-xs w-full sm:w-64"
        />
        <select
          aria-label="Filter by capability"
          value={cap}
          onChange={(e) => setCap(e.target.value)}
          className="rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-xs"
        >
          <option value="">All capabilities</option>
          <option value="interpret">interpret</option>
          <option value="schedule">schedule</option>
          <option value="verify">verify</option>
          <option value="review">review</option>
        </select>
        <select
          aria-label="Filter by availability"
          value={avail}
          onChange={(e) => setAvail(e.target.value)}
          className="rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-xs"
        >
          <option value="">All statuses</option>
          <option value="online">Online</option>
          <option value="quarantined">Quarantined</option>
          <option value="offline">Offline / Fault Test</option>
        </select>
        <select
          aria-label="Minimum trust score"
          value={minTrust}
          onChange={(e) => setMinTrust(Number(e.target.value))}
          className="rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-xs"
        >
          <option value={0}>Any trust</option>
          <option value={60}>Trust ≥ 60</option>
          <option value={80}>Trust ≥ 80</option>
        </select>
        <button
          type="button"
          onClick={onOpenRegister}
          className="sm:ml-auto inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
        >
          <Plus className="w-3.5 h-3.5" /> Register Agent
        </button>
      </section>

      {!filtered.length && <div className="empty-state"><h3 className="font-semibold mb-1">No agents match these filters</h3><p className="text-sm text-slate-500 mb-3">Try a different name, capability, or trust score.</p><button type="button" className="text-sm text-indigo-600 font-semibold" onClick={() => { setSearch(""); setCap(""); setAvail(""); setMinTrust(0); }}>Clear filters</button></div>}

      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
        {filtered.map((a) => {
          const sc = a.scores[a.skill] ?? 0;
          const isTest = a.handler === "fault" || a.handler === "review";
          const fill =
            sc < minScore
              ? "bg-red-600"
              : sc >= 80
                ? "bg-emerald-600"
                : "bg-indigo-600";
          return (
            <article
              key={a.id}
              className="bg-white border border-[#E4E7EC] rounded-xl p-4 shadow-xs flex flex-col gap-3 hover:border-[#D0D5DD] transition"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5 min-w-0">
                  <span
                    className={`w-9 h-9 rounded-lg font-bold text-sm grid place-items-center shrink-0 ${
                      a.handler === "fault"
                        ? "bg-red-100 text-red-700"
                        : a.handler === "review"
                          ? "bg-slate-100 text-slate-700"
                          : a.skill === "schedule"
                            ? "bg-emerald-100 text-emerald-700"
                            : a.skill === "verify"
                              ? "bg-amber-100 text-amber-800"
                              : "bg-indigo-100 text-indigo-700"
                    }`}
                  >
                    {a.name[0]}
                  </span>
                  <div className="min-w-0">
                    <h3 className="font-bold text-[15px] text-[#101828] truncate">
                      {a.name}
                    </h3>
                    <div className="font-mono text-[11px] text-[#667085] truncate">
                      {a.id} · {a.fingerprint.slice(0, 10)}
                    </div>
                  </div>
                </div>
                <StatusBadge
                  status={
                    a.quarantined
                      ? "QUARANTINED"
                      : !isAvailable(a)
                        ? "OFFLINE"
                        : a.approved
                          ? "VERIFIED"
                          : "PENDING"
                  }
                />
              </div>

              <div className="flex flex-wrap gap-1.5">
                <span
                  className={`px-2 py-0.5 rounded-full text-[10.5px] font-semibold border ${
                    a.external_endpoint
                      ? "bg-sky-50 text-sky-700 border-sky-200"
                      : a.external_key
                        ? "bg-amber-50 text-amber-800 border-amber-200"
                        : "bg-slate-50 text-slate-600 border-slate-200"
                  }`}
                >
                  {a.external_endpoint
                    ? "External HTTP"
                    : a.external_key
                      ? "External (no endpoint)"
                      : "Local Process"}
                </span>
                {a.external_endpoint && (
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10.5px] font-semibold border ${
                      a.trial_passed
                        ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                        : "bg-amber-50 text-amber-800 border-amber-200"
                    }`}
                  >
                    {a.trial_passed ? "Trial Passed" : "Trial Pending"}
                  </span>
                )}
              </div>

              <p className="text-xs text-[#475467] min-h-[34px]">
                {a.description}
              </p>

              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span className="text-[#667085]">
                    {a.skill} trust{" "}
                    <span className="ml-1 px-1.5 py-0.5 rounded bg-slate-100 text-[10px] font-semibold text-slate-600">
                      {isTest ? "Test" : "Core"}
                    </span>
                  </span>
                  <strong
                    className={`tabular-nums ${
                      sc < minScore ? "text-red-600" : "text-[#101828]"
                    }`}
                  >
                    {sc} / 100
                  </strong>
                </div>
                <div className="relative h-2 bg-slate-200 rounded-full">
                  <div
                    className={`h-full rounded-full ${fill}`}
                    style={{ width: `${Math.max(0, Math.min(100, sc))}%` }}
                  />
                  <div
                    className="absolute -top-0.5 -bottom-0.5 w-0.5 bg-[#101828]/50"
                    style={{ left: `${minScore}%` }}
                  />
                </div>
              </div>

              <div className="text-[11.5px] text-[#667085]">
                Owner: <strong className="text-[#475467]">{a.owner}</strong> ·{" "}
                <span className="font-mono">{a.permissions.join(", ")}</span>
              </div>

              <div className="pt-2.5 border-t border-[#E4E7EC] flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => onOpenPassport(a.id)}
                  className="px-2.5 py-1 rounded-md border border-[#E4E7EC] text-[11.5px] font-semibold text-[#475467] hover:bg-[#F9FAFB]"
                >
                  Open Trust Passport
                </button>
                <button
                  type="button"
                  onClick={() => onToggleQuarantine(a.id, !a.quarantined, a.name)}
                  className={`px-2.5 py-1 rounded-md border text-[11.5px] font-semibold ${
                    a.quarantined
                      ? "bg-emerald-600 border-emerald-600 text-white hover:bg-emerald-700"
                      : "bg-red-50 border-red-200 text-red-700 hover:bg-red-100"
                  }`}
                >
                  {a.quarantined ? "Restore" : "Quarantine"}
                </button>
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
}
