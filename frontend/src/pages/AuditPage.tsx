import { useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import type { AuditEvent, RelayState } from "../types/relay";

type Tab = "audit" | "trust" | "incidents" | "reviews";

export function AuditPage({ state }: { state: RelayState }) {
  const [tab, setTab] = useState<Tab>("audit");
  const [search, setSearch] = useState("");
  const [actor, setActor] = useState("");
  const [outcome, setOutcome] = useState("");
  const [expanded, setExpanded] = useState<AuditEvent | null>(null);

  const actors = [...new Set(state.audit_events.map((e) => e.actor))].sort();
  const outcomes = [...new Set(state.audit_events.map((e) => e.outcome))].sort();

  const filteredAudit = state.audit_events.filter((r) => {
    if (actor && r.actor !== actor) return false;
    if (outcome && r.outcome !== outcome) return false;
    if (search) {
      const hay = `${r.actor} ${r.action} ${r.detail} ${r.outcome} ${r.scenario || ""}`.toLowerCase();
      if (!hay.includes(search.toLowerCase())) return false;
    }
    return true;
  });

  return (
    <div className="space-y-5">
      <div className="page-intro"><div><p className="eyebrow">ACCOUNTABILITY</p><h2>Every decision leaves a trail.</h2><p>Inspect the work, follow reputation changes, and take the evidence with you.</p></div></div>
    <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-[15px] font-bold text-[#101828]">
            Persistent Evidence &amp; Trust Ledger
          </h2>
          <p className="text-xs text-[#667085]">
            Session <span className="font-mono">{state.id.slice(0, 12)}</span> · Saved locally across sessions
          </p>
        </div>
        <a
          href="/api/v1/export"
          className="px-3 py-1.5 rounded-lg border border-[#E4E7EC] text-xs font-semibold text-[#475467] hover:bg-[#F9FAFB]"
        >
          Export evidence
        </a>
      </div>

      <div className="flex gap-1 border-b border-[#E4E7EC] overflow-x-auto">
        {(
          [
            ["audit", `Audit Log (${state.audit_events.length})`],
            ["trust", `Trust Events (${state.trust_events.length})`],
            ["incidents", `Security Incidents (${state.incidents.length})`],
            ["reviews", `Reviews (${state.review_attempts.length})`],
          ] as Array<[Tab, string]>
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            aria-pressed={tab === key}
            onClick={() => setTab(key)}
            className={`px-3.5 py-2.5 text-[13px] font-semibold border-b-2 whitespace-nowrap transition ${
              tab === key
                ? "border-indigo-600 text-indigo-600"
                : "border-transparent text-[#667085] hover:text-[#101828]"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "audit" && (
        <>
          <div className="flex flex-wrap gap-2">
            <input
              aria-label="Search audit log"
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search action or detail…"
              className="rounded-lg border border-[#D0D5DD] px-3 py-1.5 text-xs w-full sm:w-60"
            />
            <select
              aria-label="Filter by actor"
              value={actor}
              onChange={(e) => setActor(e.target.value)}
              className="rounded-lg border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All actors</option>
              {actors.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by outcome"
              value={outcome}
              onChange={(e) => setOutcome(e.target.value)}
              className="rounded-lg border border-[#D0D5DD] bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All outcomes</option>
              {outcomes.map((o) => (
                <option key={o} value={o}>
                  {o}
                </option>
              ))}
            </select>
          </div>
          <div className="overflow-x-auto rounded-xl border border-[#E4E7EC]">
            <table className="w-full text-xs border-collapse">
              <thead className="bg-[#F9FAFB] text-[#667085] uppercase text-[10.5px] tracking-wide">
                <tr>
                  <th className="p-2.5 text-left border-b border-[#E4E7EC]">Time</th>
                  <th className="p-2.5 text-left border-b border-[#E4E7EC]">Actor</th>
                  <th className="p-2.5 text-left border-b border-[#E4E7EC]">Action</th>
                  <th className="p-2.5 text-left border-b border-[#E4E7EC]">Permission</th>
                  <th className="p-2.5 text-left border-b border-[#E4E7EC]">Signature</th>
                  <th className="p-2.5 text-left border-b border-[#E4E7EC]">Outcome</th>
                  <th className="p-2.5 text-left border-b border-[#E4E7EC]">Trust Impact</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E4E7EC]">
                {filteredAudit.map((r) => (
                  <tr
                    key={r.id}
                    onClick={() => setExpanded(expanded?.id === r.id ? null : r)}
                    className="hover:bg-[#F9FAFB] cursor-pointer"
                  >
                    <td className="p-2.5 font-mono whitespace-nowrap">
                      {new Date(r.timestamp).toLocaleTimeString("en-GB")}
                    </td>
                    <td className="p-2.5 font-mono">{r.actor}</td>
                    <td className="p-2.5">
                      <strong className="text-[#101828]">{r.action}</strong>
                      <div className="text-[11px] text-[#667085]">{r.detail}</div>
                    </td>
                    <td className="p-2.5 font-mono">{r.permission || "—"}</td>
                    <td className="p-2.5">
                      {r.signature_status ? <StatusBadge status={r.signature_status} /> : "—"}
                    </td>
                    <td className="p-2.5">
                      <StatusBadge status={r.outcome} />
                    </td>
                    <td className="p-2.5">{r.trust_impact || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {expanded && (
            <pre className="p-3 rounded-lg bg-[#0F172A] text-slate-200 font-mono text-[11px] overflow-x-auto whitespace-pre-wrap">
              {JSON.stringify(expanded, null, 2)}
            </pre>
          )}
        </>
      )}

      {tab === "trust" && (
        <div className="overflow-x-auto rounded-xl border border-[#E4E7EC]">
          <table className="w-full text-xs border-collapse">
            <thead className="bg-[#F9FAFB] text-[#667085] uppercase text-[10.5px]">
              <tr>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Time</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Agent</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Capability</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Score</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Delta</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E4E7EC]">
              {state.trust_events.map((r) => (
                <tr key={r.id}>
                  <td className="p-2.5 font-mono whitespace-nowrap">
                    {new Date(r.created_at).toLocaleTimeString("en-GB")}
                  </td>
                  <td className="p-2.5 font-semibold">{r.agent_name}</td>
                  <td className="p-2.5 font-mono">{r.capability}</td>
                  <td className="p-2.5 tabular-nums">
                    {r.previous_score} → <strong>{r.new_score}</strong>
                  </td>
                  <td
                    className={`p-2.5 font-bold tabular-nums ${
                      r.delta >= 0 ? "text-emerald-700" : "text-red-700"
                    }`}
                  >
                    {r.delta >= 0 ? "+" : ""}
                    {r.delta}
                  </td>
                  <td className="p-2.5">{r.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "incidents" && (
        <div className="overflow-x-auto rounded-xl border border-[#E4E7EC]">
          <table className="w-full text-xs border-collapse">
            <thead className="bg-[#F9FAFB] text-[#667085] uppercase text-[10.5px]">
              <tr>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Scenario</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Claimed</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Verified Actor</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Response</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Outcome</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Impact</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E4E7EC]">
              {state.incidents.map((r) => (
                <tr key={r.id}>
                  <td className="p-2.5 font-semibold">{r.scenario_type}</td>
                  <td className="p-2.5">{r.claimed_identity}</td>
                  <td className="p-2.5 font-mono">{r.verified_actor}</td>
                  <td className="p-2.5">{r.response}</td>
                  <td className="p-2.5">
                    <StatusBadge status={r.outcome} />
                  </td>
                  <td className="p-2.5">{r.reputation_impact}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "reviews" && (
        <div className="overflow-x-auto rounded-xl border border-[#E4E7EC]">
          <table className="w-full text-xs border-collapse">
            <thead className="bg-[#F9FAFB] text-[#667085] uppercase text-[10.5px]">
              <tr>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Reviewer</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Author</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Artifact</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Decision</th>
                <th className="p-2.5 text-left border-b border-[#E4E7EC]">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E4E7EC]">
              {state.review_attempts.map((r) => (
                <tr key={r.id}>
                  <td className="p-2.5 font-mono">{r.reviewer}</td>
                  <td className="p-2.5 font-mono">{r.author}</td>
                  <td className="p-2.5 font-mono">{r.artifact.slice(0, 10)}</td>
                  <td className="p-2.5">
                    <StatusBadge status={r.decision} />
                  </td>
                  <td className="p-2.5">
                    {r.reason || "Valid participant review (+0 pts)"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
    </div>
  );
}
