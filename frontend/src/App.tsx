import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import {
  CatalogueModal,
  ConfirmFreshModal,
  EventDetailModal,
  RegisterAgentModal,
  RejectModal,
  SampleRequestsModal,
} from "./components/Modals";
import { TrustPassportDrawer } from "./components/TrustPassportDrawer";
import { useRelayState } from "./hooks/useRelayState";
import { AppShell } from "./layouts/AppShell";
import { AgentsPage } from "./pages/AgentsPage";
import { AttacksPage } from "./pages/AttacksPage";
import { AuditPage } from "./pages/AuditPage";
import { NetworkPage } from "./pages/NetworkPage";
import { OverviewPage } from "./pages/OverviewPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import { api } from "./services/api";
import type { RouteId, TaskEvent } from "./types/relay";

const VALID_ROUTES: RouteId[] = [
  "overview",
  "workspace",
  "network",
  "agents",
  "attacks",
  "audit",
];

function readHashRoute(): RouteId {
  const h = location.hash.slice(1) as RouteId;
  return VALID_ROUTES.includes(h) ? h : "overview";
}

export default function App() {
  const { state, connected, notice, setNotice, refresh, runAction } =
    useRelayState();
  const [route, setRoute] = useState<RouteId>(readHashRoute);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [passportId, setPassportId] = useState<string | null>(null);
  const [showRegister, setShowRegister] = useState(false);
  const [showCatalogue, setShowCatalogue] = useState(false);
  const [showFresh, setShowFresh] = useState(false);
  const [showSamples, setShowSamples] = useState(false);
  const [rejectTaskId, setRejectTaskId] = useState<string | null>(null);
  const [detailEvent, setDetailEvent] = useState<TaskEvent | null>(null);

  const [draft, setDraft] = useState({
    activity: "Robotics workshop",
    seats: 30,
    allowed: ["09:00", "10:00"],
    manual: false,
  });

  useEffect(() => {
    const onHash = () => setRoute(readHashRoute());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const navigate = (r: RouteId) => {
    setRoute(r);
    if (location.hash !== `#${r}`) history.replaceState(null, "", `#${r}`);
  };

  const selectedTask = state?.tasks.length
    ? state.tasks.find((t) => t.id === selectedTaskId) || state.tasks[0]
    : null;

  const handleStopActive = () => {
    const active = state?.tasks.find(
      (t) => t.status === "RUNNING" || t.status === "AWAITING_APPROVAL"
    );
    if (active) {
      runAction(
        () => api.stopTask(active.id, "Stopped from top bar"),
        "Active task stopped safely."
      );
    }
  };

  const handleRunScenario = (
    name: "impersonation" | "fake-reviews" | "valid-review" | "bad-work"
  ) => {
    runAction(async () => {
      const res = await api.runScenario(name);
      if (name === "bad-work" && res.id) {
        setSelectedTaskId(res.id);
        navigate("workspace");
      } else {
        navigate("attacks");
      }
      return res;
    });
  };

  return (
    <AppShell
      route={route}
      onNavigate={navigate}
      state={state}
      connected={connected}
      notice={notice}
      onDismissNotice={() => setNotice(null)}
      onOpenCatalogue={() => setShowCatalogue(true)}
      onOpenFresh={() => setShowFresh(true)}
      onStopActive={handleStopActive}
    >
      {!state ? (
        <div className="py-16 text-center text-sm text-[#667085]">
          Connecting to local Relay backend…
        </div>
      ) : (
        <>
          <AnimatePresence mode="wait">
            <motion.div
              key={route}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.16, ease: "easeOut" }}
            >
              {route === "overview" && (
            <OverviewPage
              state={state}
              onNavigate={navigate}
              onOpenSamples={() => setShowSamples(true)}
              onOpenTask={(id) => {
                setSelectedTaskId(id);
                navigate("workspace");
              }}
              onLaunchNatural={(text) =>
                runAction(async () => {
                  const t = await api.createNaturalTask({
                    request: text,
                    manual: false,
                  });
                  setSelectedTaskId(t.id);
                  setDraft({
                    activity: t.request.text,
                    seats: t.request.seats,
                    allowed: [...t.request.allowed],
                    manual: false,
                  });
                  navigate("workspace");
                })
              }
              onRunScenario={handleRunScenario}
              onError={(msg) => setNotice({ msg, kind: "error" })}
            />
          )}

          {route === "workspace" && (
            <WorkspacePage
              state={state}
              draft={draft}
              setDraft={setDraft}
              selectedTask={selectedTask}
              onSelectTask={setSelectedTaskId}
              onStartTask={() => {
                if (!draft.allowed.length) {
                  setNotice({
                    msg: "Select at least one allowed Monday time slot.",
                    kind: "error",
                  });
                  return;
                }
                runAction(async () => {
                  const t = await api.createTask({
                    text: draft.activity,
                    seats: draft.seats,
                    allowed: draft.allowed,
                    manual: draft.manual,
                  });
                  setSelectedTaskId(t.id);
                });
              }}
              onStep={(id) => runAction(() => api.stepTask(id))}
              onApprove={(id) =>
                runAction(
                  () => api.approveTask(id),
                  "Recommendation approved and verified contributors rewarded."
                )
              }
              onOpenReject={(id) => setRejectTaskId(id)}
              onStop={(id) =>
                runAction(
                  () => api.stopTask(id),
                  "Task stopped safely. No further agents will execute."
                )
              }
              onOpenSamples={() => setShowSamples(true)}
              onOpenRegister={() => setShowRegister(true)}
              onOpenPassport={setPassportId}
              onOpenEvent={setDetailEvent}
            />
          )}

          {route === "network" && (
            <NetworkPage
              state={state}
              selectedTask={selectedTask}
              onSelectTask={setSelectedTaskId}
              onOpenPassport={setPassportId}
              onError={(msg) => setNotice({ msg, kind: "error" })}
            />
          )}

          {route === "agents" && (
            <AgentsPage
              state={state}
              onOpenRegister={() => setShowRegister(true)}
              onOpenPassport={setPassportId}
              onToggleQuarantine={(id, blocked, name) =>
                runAction(
                  () => api.setQuarantine(id, blocked),
                  blocked
                    ? `${name} quarantined from discovery.`
                    : `${name} restored to discovery.`
                )
              }
            />
          )}

          {route === "attacks" && (
            <AttacksPage
              state={state}
              onRunScenario={handleRunScenario}
              onOpenTask={(id) => {
                setSelectedTaskId(id);
                navigate("workspace");
              }}
              onNavigate={navigate}
              onOpenFresh={() => setShowFresh(true)}
              onRefresh={() => refresh(true)}
              onError={(msg) => setNotice({ msg, kind: "error" })}
            />
          )}

          {route === "audit" && <AuditPage state={state} />}
            </motion.div>
          </AnimatePresence>

          <TrustPassportDrawer
            agentId={passportId}
            onClose={() => setPassportId(null)}
            onToggleQuarantine={(id, blocked, name) =>
              runAction(
                () => api.setQuarantine(id, blocked),
                blocked
                  ? `${name} quarantined from discovery.`
                  : `${name} restored to discovery.`
              )
            }
          />

          {showRegister && (
            <RegisterAgentModal
              minScore={state.policy.min_score}
              onClose={() => setShowRegister(false)}
              onSubmit={(body) =>
                runAction(
                  () => api.registerAgent(body),
                  `Registered ${body.name} with Ed25519 key and policy trust ${state.policy.min_score}.`
                )
              }
            />
          )}

          {showCatalogue && (
            <CatalogueModal
              catalogue={state.catalogue}
              task={selectedTask}
              onClose={() => setShowCatalogue(false)}
            />
          )}

          {showFresh && (
            <ConfirmFreshModal
              onClose={() => setShowFresh(false)}
              onConfirm={() => {
                setSelectedTaskId(null);
                runAction(
                  () => api.freshSession(),
                  "Fresh demo session ready."
                );
              }}
            />
          )}

          {showSamples && (
            <SampleRequestsModal
              requests={state.catalogue.requests}
              onClose={() => setShowSamples(false)}
              onLoad={(q) => {
                setDraft({
                  ...draft,
                  activity: q.text,
                  seats: q.seats,
                  allowed: [...q.allowed],
                });
                navigate("workspace");
              }}
            />
          )}

          {rejectTaskId && (
            <RejectModal
              onClose={() => setRejectTaskId(null)}
              onConfirm={(reason) =>
                runAction(
                  () => api.rejectTask(rejectTaskId, reason),
                  "Proposal rejected and logged with reason."
                )
              }
            />
          )}

          {detailEvent && (
            <EventDetailModal
              event={detailEvent}
              state={state}
              onClose={() => setDetailEvent(null)}
            />
          )}
        </>
      )}
    </AppShell>
  );
}
