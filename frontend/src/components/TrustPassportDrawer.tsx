import { X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { api } from "../services/api";
import type { AgentPassport } from "../types/relay";
import { StatusBadge } from "./StatusBadge";
import { useDialog } from "../hooks/useDialog";

export function TrustPassportDrawer({
  agentId,
  onClose,
  onToggleQuarantine,
  onRefreshState,
}: {
  agentId: string | null;
  onClose: () => void;
  onToggleQuarantine: (agentId: string, blocked: boolean, name: string) => void;
  onRefreshState?: () => void;
}) {
  const [passport, setPassport] = useState<AgentPassport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [extBusy, setExtBusy] = useState(false);
  const [extMsg, setExtMsg] = useState<{ text: string; ok: boolean } | null>(null);
  const dialogRef = useDialog(Boolean(agentId), onClose);

  useEffect(() => {
    setExtMsg(null);
  }, [agentId]);

  useEffect(() => {
    if (!agentId) {
      setPassport(null);
      setError(null);
      return;
    }
    let alive = true;
    setPassport(null);
    setError(null);
    api
      .getPassport(agentId)
      .then((p) => {
        if (alive) setPassport(p);
      })
      .catch((e) => {
        if (alive) setError(e.message || "Failed to load Trust Passport");
      });
    return () => {
      alive = false;
    };
  }, [agentId]);

  const minScore = passport?.policy_min_score ?? 60;
  const isTest =
    passport?.handler === "fault" || passport?.handler === "review";

  return (
    <AnimatePresence>
      {agentId && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-[#101828]/40 z-50 backdrop-blur-[1px]"
          />
          <motion.div
            ref={dialogRef}
            role="dialog"
            aria-modal="true"
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 360, damping: 36 }}
            aria-label="Agent Trust Passport"
            className="fixed top-0 right-0 h-full w-full max-w-[460px] bg-white border-l border-[#E4E7EC] shadow-2xl z-60 flex flex-col"
          >
            <div className="px-5 py-4 border-b border-[#E4E7EC] flex items-start justify-between gap-3">
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wider text-indigo-600">
                  Trust Passport
                </div>
                <h2 className="text-lg font-bold text-[#101828]">
                  {passport?.name || "Loading…"}
                </h2>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close Trust Passport"
                className="w-8 h-8 rounded-lg border border-[#E4E7EC] grid place-items-center text-[#475467] hover:bg-[#F9FAFB]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4">
              {error && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
                  {error}
                </div>
              )}
              {!passport && !error && (
                <div className="py-10 text-center text-sm text-[#667085]">
                  Loading verified identity &amp; history…
                </div>
              )}
              {passport && (
                <>
                  <div className="flex flex-wrap gap-1.5 items-center">
                    <StatusBadge status={passport.verification_status} />
                    <StatusBadge status={passport.availability} />
                    <StatusBadge status={passport.risk_status} />
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold border bg-indigo-50 text-indigo-700 border-indigo-200">
                      {isTest ? "Test Identity" : "Legitimate Agent"}
                    </span>
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${
                        passport.external_endpoint
                          ? "bg-sky-50 text-sky-700 border-sky-200"
                          : "bg-slate-50 text-slate-600 border-slate-200"
                      }`}
                    >
                      {passport.external_endpoint ? "External HTTP" : "Local"}
                    </span>
                  </div>

                  <p className="text-[13px] text-[#475467]">{passport.description}</p>

                  <div className="rounded-xl border border-[#E4E7EC] p-3.5 divide-y divide-[#E4E7EC] text-[12.5px]">
                    <Row label="Agent ID" value={passport.id} mono />
                    <Row label="Approved Owner" value={`${passport.owner} (simulated)`} />
                    <Row label="Key Fingerprint" value={passport.fingerprint} mono />
                    <Row label="Key Version" value={`v${passport.key_version ?? 1}`} mono />
                    {passport.revoked_keys && passport.revoked_keys.length > 0 && (
                      <Row
                        label="Revoked Keys"
                        value={passport.revoked_keys.map((k) => `v${k.version} (${k.fingerprint.slice(0, 8)})`).join(", ")}
                        mono
                      />
                    )}
                    {passport.probation_capabilities && passport.probation_capabilities.length > 0 && (
                      <Row
                        label="Probation"
                        value={passport.probation_capabilities.join(", ")}
                      />
                    )}
                    <Row label="Endpoint" value={passport.endpoint} mono />
                    {passport.external_endpoint && (
                      <>
                        <Row
                          label="Capability Trial"
                          value={passport.trial_passed ? "Passed" : "Pending / Failed"}
                        />
                        <Row
                          label="Health Check"
                          value={
                            passport.health_ok
                              ? "Reachable"
                              : passport.external_unavailable_reason || "Unavailable"
                          }
                        />
                      </>
                    )}
                    <Row
                      label="Completed / Failed"
                      value={`${passport.completed_tasks || 0} / ${passport.failed_tasks || 0}`}
                    />
                    <Row
                      label="Verification Rate"
                      value={
                        passport.verification_success_rate === null
                          ? "No audits yet"
                          : `${passport.verification_success_rate}%`
                      }
                    />
                  </div>

                  <div>
                    <h3 className="text-[13px] font-semibold text-[#101828] mb-2.5">
                      Capability-Specific Trust{" "}
                      <span className="text-[#667085] font-normal">
                        (min {minScore} · {passport.synthetic_seed === false ? "baseline" : "synthetic seed"})
                      </span>
                    </h3>
                    <div className="space-y-3">
                      {Object.entries(passport.scores).map(([cap, sc]) => {
                        const pct = Math.max(0, Math.min(100, sc));
                        const fill =
                          pct < minScore
                            ? "bg-red-600"
                            : pct >= 80
                              ? "bg-emerald-600"
                              : "bg-indigo-600";
                        return (
                          <div key={cap}>
                            <div className="flex justify-between text-xs mb-1">
                              <span className="font-semibold text-[#101828]">{cap}</span>
                              <span className="tabular-nums font-bold">
                                {pct} / 100
                              </span>
                            </div>
                            <div className="relative h-2 bg-slate-200 rounded-full">
                              <div
                                className={`h-full rounded-full ${fill}`}
                                style={{ width: `${pct}%` }}
                              />
                              <div
                                className="absolute -top-0.5 -bottom-0.5 w-0.5 bg-[#101828]/50"
                                style={{ left: `${minScore}%` }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <h3 className="text-[13px] font-semibold text-[#101828] mb-2">
                      Permissions Scope
                    </h3>
                    <div className="flex flex-wrap gap-1.5">
                      {passport.permissions.map((pm) => (
                        <span
                          key={pm}
                          className="px-2 py-0.5 rounded-md bg-indigo-50 text-indigo-700 border border-indigo-200 font-mono text-[11px] font-semibold"
                        >
                          {pm}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div>
                    <h3 className="text-[13px] font-semibold text-[#101828] mb-2">
                      Recent Reputation Evidence
                    </h3>
                    {passport.trust_events.length ? (
                      <div className="divide-y divide-[#E4E7EC] border border-[#E4E7EC] rounded-lg px-3">
                        {passport.trust_events.slice(0, 6).map((te) => (
                          <div
                            key={te.id}
                            className="py-2 flex items-center justify-between gap-2 text-xs"
                          >
                            <span className="text-[#475467] truncate">
                              {te.capability} · {te.reason}
                            </span>
                            <span
                              className={`font-bold whitespace-nowrap tabular-nums ${
                                te.delta >= 0 ? "text-emerald-700" : "text-red-700"
                              }`}
                            >
                              {te.previous_score} → {te.new_score} (
                              {te.delta >= 0 ? "+" : ""}
                              {te.delta})
                            </span>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-[#667085]">
                        {passport.synthetic_seed === false ? "Enrolled baseline score" : "Synthetic baseline score"} ({passport.scores[passport.skill]}). No verified changes yet.
                      </p>
                    )}
                  </div>

                  <div>
                    <h3 className="text-[13px] font-semibold text-[#101828] mb-2">
                      Security Incidents
                    </h3>
                    {passport.security_incidents.length ? (
                      <div className="space-y-2">
                        {passport.security_incidents.slice(0, 5).map((inc) => (
                          <div
                            key={inc.id}
                            className="p-2.5 rounded-lg border border-red-200 bg-red-50 text-xs"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <strong className="text-red-800">
                                {inc.scenario_type.replaceAll("_", " ")}
                              </strong>
                              <StatusBadge status={inc.outcome} />
                            </div>
                            <p className="text-red-700 mt-1">{inc.response}</p>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-[#667085]">
                        No security incidents involving this agent.
                      </p>
                    )}
                  </div>

                  <details className="rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] p-3">
                    <summary className="text-xs font-semibold text-[#475467] cursor-pointer">
                      Signed Ed25519 Registration Proof
                    </summary>
                    <pre className="mt-2 p-3 rounded-lg bg-[#0F172A] text-slate-200 font-mono text-[11px] overflow-x-auto whitespace-pre-wrap break-all">
                      {JSON.stringify(passport.enrolment, null, 2)}
                    </pre>
                  </details>

                  {passport.external_endpoint && (
                    <div className="rounded-lg border border-sky-200 bg-sky-50/70 p-3 space-y-2">
                      <div className="text-xs font-semibold text-sky-900">
                        External Process Controls
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          disabled={extBusy}
                          onClick={async () => {
                            setExtBusy(true);
                            setExtMsg(null);
                            try {
                              const res = await api.runExternalTrial(passport.id);
                              setPassport(res.agent);
                              setExtMsg({ text: "Capability trial passed; agent eligible for discovery.", ok: true });
                              onRefreshState?.();
                            } catch (e) {
                              const fresh = await api.getPassport(passport.id).catch(() => null);
                              if (fresh) setPassport(fresh);
                              setExtMsg({ text: e instanceof Error ? e.message : "Trial failed", ok: false });
                              onRefreshState?.();
                            } finally {
                              setExtBusy(false);
                            }
                          }}
                          className="px-3 py-1.5 rounded-lg bg-sky-700 text-white text-xs font-semibold hover:bg-sky-800 disabled:opacity-45"
                        >
                          Run Trial
                        </button>
                        <button
                          type="button"
                          disabled={extBusy}
                          onClick={async () => {
                            setExtBusy(true);
                            setExtMsg(null);
                            try {
                              const res = await api.checkExternalHealth(passport.id);
                              setPassport(res.agent);
                              setExtMsg({ text: "Health check passed.", ok: true });
                              onRefreshState?.();
                            } catch (e) {
                              const fresh = await api.getPassport(passport.id).catch(() => null);
                              if (fresh) setPassport(fresh);
                              setExtMsg({ text: e instanceof Error ? e.message : "Health check failed", ok: false });
                              onRefreshState?.();
                            } finally {
                              setExtBusy(false);
                            }
                          }}
                          className="px-3 py-1.5 rounded-lg border border-sky-300 bg-white text-sky-900 text-xs font-semibold hover:bg-sky-100 disabled:opacity-45"
                        >
                          Check Health
                        </button>
                      </div>
                      {extMsg && (
                        <p className={`text-[11.5px] font-medium ${extMsg.ok ? "text-emerald-800" : "text-red-700"}`}>
                          {extMsg.text}
                        </p>
                      )}
                    </div>
                  )}

                  <div className="pt-3 border-t border-[#E4E7EC] flex flex-wrap items-center gap-2.5">
                    {!passport.external_endpoint && (
                      <button
                        type="button"
                        disabled={extBusy}
                        onClick={async () => {
                          setExtBusy(true);
                          setExtMsg(null);
                          try {
                            const res = await api.rotateAgentKey(passport.id);
                            setPassport(res.agent);
                            setExtMsg({
                              text: `Rotated to v${res.agent.key_version}; revoked v${res.revoked.version}.`,
                              ok: true,
                            });
                            onRefreshState?.();
                          } catch (e) {
                            setExtMsg({
                              text: e instanceof Error ? e.message : "Key rotation failed",
                              ok: false,
                            });
                          } finally {
                            setExtBusy(false);
                          }
                        }}
                        className="px-3.5 py-2 rounded-lg text-xs font-semibold border border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100 disabled:opacity-45"
                      >
                        Rotate Key
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => {
                        onClose();
                        onToggleQuarantine(
                          passport.id,
                          !passport.quarantined,
                          passport.name
                        );
                      }}
                      className={`px-3.5 py-2 rounded-lg text-xs font-semibold border transition ${
                        passport.quarantined
                          ? "bg-emerald-600 border-emerald-600 text-white hover:bg-emerald-700"
                          : "bg-red-50 border-red-200 text-red-700 hover:bg-red-100"
                      }`}
                    >
                      {passport.quarantined ? "Restore Agent" : "Quarantine Agent"}
                    </button>
                    <span className="text-[11px] text-[#667085]">
                      Quarantining stops active tasks using this agent.
                    </span>
                  </div>
                  {extMsg && !passport.external_endpoint && (
                    <p className={`text-[11.5px] font-medium ${extMsg.ok ? "text-emerald-800" : "text-red-700"}`}>
                      {extMsg.text}
                    </p>
                  )}
                </>
              )}
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}

function Row({
  label,
  value,
  mono = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="py-1.5 flex items-center justify-between gap-3">
      <span className="text-[#667085]">{label}</span>
      <span
        className={`font-semibold text-[#101828] text-right truncate ${
          mono ? "font-mono text-[11.5px]" : ""
        }`}
      >
        {value}
      </span>
    </div>
  );
}
