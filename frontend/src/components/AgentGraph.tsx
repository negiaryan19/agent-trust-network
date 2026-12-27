import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { ShieldCheck } from "lucide-react";
import { useMemo } from "react";
import type { AgentProfile, RelayState, RelayTask } from "../types/relay";

function toneFor(agent: AgentProfile, task: RelayTask | null, minScore: number) {
  if (agent.quarantined)
    return { bg: "#FEF2F2", border: "#DC2626", text: "#DC2626", label: "Quarantined" };
  if (task && (task.blocked || []).includes(agent.id))
    return { bg: "#FEF2F2", border: "#DC2626", text: "#DC2626", label: "Rejected" };
  if (task?.assignment?.actor === agent.id && task.status === "RUNNING")
    return { bg: "#FFFBEB", border: "#D97706", text: "#D97706", label: "Running" };
  const accepted = new Set(
    Object.values(task?.accepted || {}).map((x) => x.body.actor)
  );
  if (accepted.has(agent.id))
    return {
      bg: "#ECFDF5",
      border: "#059669",
      text: "#059669",
      label: task?.status === "COMPLETED" ? "Verified" : "Accepted",
    };
  if (agent.handler === "fault" && !(task && task.bad))
    return { bg: "#F9FAFB", border: "#98A2B3", text: "#667085", label: "Offline" };
  if (agent.external_key || !agent.online)
    return { bg: "#F9FAFB", border: "#98A2B3", text: "#667085", label: "Offline" };
  if ((agent.scores[agent.skill] ?? 0) < minScore)
    return { bg: "#FEF2F2", border: "#DC2626", text: "#DC2626", label: "Low trust" };
  return { bg: "#EFF6FF", border: "#2563EB", text: "#2563EB", label: "Available" };
}

export function AgentGraph({
  state,
  task,
  showTests,
  onSelectAgent,
}: {
  state: RelayState;
  task: RelayTask | null;
  showTests: boolean;
  onSelectAgent: (id: string) => void;
}) {
  const minScore = state.policy.min_score;

  const { nodes, edges } = useMemo(() => {
    const all = Object.values(state.agents);
    const scouts = all.filter((a) => a.skill === "interpret");
    const schedulers = all.filter(
      (a) => a.skill === "schedule" && (showTests || a.handler !== "fault")
    );
    const auditors = all.filter((a) => a.skill === "verify");
    const testReviewers = showTests
      ? all.filter((a) => a.handler === "review")
      : [];

    const outNodes: Node[] = [];
    const present = new Set<string>();

    const makeNode = (a: AgentProfile, x: number, y: number): Node => {
      present.add(a.id);
      const tone = toneFor(a, task, minScore);
      const score = a.scores[a.skill] ?? 0;
      return {
        id: a.id,
        position: { x, y },
        draggable: true,
        style: {
          width: 176,
          padding: 10,
          borderRadius: 12,
          border: `2px solid ${tone.border}`,
          background: tone.bg,
          boxShadow: "0 1px 3px rgba(16,24,40,0.06)",
          cursor: "pointer",
        },
        data: {
          label: (
            <div className="text-left">
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-[13px] text-[#101828] flex items-center gap-1">
                  {a.approved && (
                    <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                  )}
                  {a.name}
                </span>
                <span
                  className="text-xs font-bold tabular-nums"
                  style={{ color: score < minScore ? "#DC2626" : "#101828" }}
                >
                  {score}
                </span>
              </div>
              <div className="flex items-center justify-between mt-1 text-[10.5px]">
                <span className="text-[#475467]">
                  {a.skill}
                  {a.handler === "fault" || a.handler === "review" ? " · test" : ""}
                </span>
                <span className="font-semibold" style={{ color: tone.text }}>
                  {tone.label}
                </span>
              </div>
              <div className="font-mono text-[9.5px] text-[#667085] mt-1">
                {a.fingerprint.slice(0, 12)}
              </div>
            </div>
          ),
        },
      };
    };

    let maxBottom = 340;
    const makeHeader = (id: string, text: string, x: number, y: number, w = 176): Node => ({
      id,
      position: { x, y },
      draggable: false,
      selectable: false,
      focusable: false,
      style: {
        width: w,
        padding: "4px 8px",
        border: "1px solid #E4E7EC",
        borderRadius: 999,
        background: "#FFFFFF",
        color: "#667085",
        fontSize: 10,
        fontWeight: 700,
        letterSpacing: "0.06em",
        textAlign: "center",
        pointerEvents: "none",
      },
      data: { label: text },
    });
    outNodes.push(makeHeader("hdr-1", "1. INTERPRET", 20, -34));
    outNodes.push(makeHeader("hdr-2", "2. SCHEDULE", 370, -34));
    outNodes.push(makeHeader("hdr-3", "3. VERIFY", 720, -34));
    scouts.forEach((a, i) => {
      const y = 160 + i * 130;
      outNodes.push(makeNode(a, 20, y));
      maxBottom = Math.max(maxBottom, y + 100);
    });
    schedulers.forEach((a, i) => {
      const y = schedulers.length <= 2 ? 95 + i * 150 : 12 + i * 138;
      outNodes.push(makeNode(a, 370, y));
      maxBottom = Math.max(maxBottom, y + 100);
    });
    auditors.forEach((a, i) => {
      const y = 160 + i * 130;
      outNodes.push(makeNode(a, 720, y));
      maxBottom = Math.max(maxBottom, y + 100);
    });
    if (testReviewers.length > 0) {
      outNodes.push(
        makeHeader("hdr-test", "ISOLATED TEST IDENTITIES", 20, maxBottom + 10, 220)
      );
    }
    testReviewers.forEach((a, i) => {
      outNodes.push(
        makeNode(
          a,
          20 + (i % 4) * 218,
          maxBottom + 48 + Math.floor(i / 4) * 112
        )
      );
    });

    const outEdges: Edge[] = [];
    if (task?.artifacts?.length) {
      for (let i = 0; i < task.artifacts.length - 1; i++) {
        const from = task.artifacts[i];
        const to = task.artifacts[i + 1];
        if (!present.has(from.body.actor) || !present.has(to.body.actor)) continue;
        if (from.body.actor === to.body.actor) continue;

        const isRecovery =
          from.body.step === "verify" &&
          from.body.output?.valid === false &&
          to.body.step === "schedule";
        const isRejected =
          !isRecovery &&
          from.body.step === "schedule" &&
          (task.blocked || []).includes(from.body.actor);

        const color = isRejected ? "#DC2626" : isRecovery ? "#D97706" : "#059669";
        const label = isRejected
          ? "rejected"
          : isRecovery
            ? "recovery retry"
            : `${from.body.step} → ${to.body.step}`;

        outEdges.push({
          id: `e-${i}-${from.body.message}`,
          source: from.body.actor,
          target: to.body.actor,
          label,
          animated: isRecovery,
          markerEnd: { type: MarkerType.ArrowClosed, color },
          style: {
            stroke: color,
            strokeWidth: 2.2,
            strokeDasharray: isRejected || isRecovery ? "6 4" : undefined,
          },
          labelStyle: { fontSize: 10, fontWeight: 700, fill: color },
          labelBgStyle: { fill: "#FFFFFF", stroke: color, strokeWidth: 0.8 },
          labelBgPadding: [6, 3],
          labelBgBorderRadius: 6,
        });
      }
      if (task.assignment && task.status === "RUNNING") {
        const last = task.artifacts[task.artifacts.length - 1].body.actor;
        const next = task.assignment.actor;
        if (present.has(last) && present.has(next) && last !== next) {
          outEdges.push({
            id: "e-active-dispatch",
            source: last,
            target: next,
            label: "dispatching",
            animated: true,
            markerEnd: { type: MarkerType.ArrowClosed, color: "#4F46E5" },
            style: { stroke: "#4F46E5", strokeWidth: 2.2 },
            labelStyle: { fontSize: 10, fontWeight: 700, fill: "#4F46E5" },
          });
        }
      }
    } else {
      for (const s of scouts) {
        for (const p of schedulers.slice(0, 2)) {
          outEdges.push({
            id: `g-${s.id}-${p.id}`,
            source: s.id,
            target: p.id,
            style: { stroke: "#CBD5E1", strokeDasharray: "4 4", strokeWidth: 1.5 },
          });
        }
      }
      for (const p of schedulers.slice(0, 2)) {
        for (const v of auditors) {
          outEdges.push({
            id: `g-${p.id}-${v.id}`,
            source: p.id,
            target: v.id,
            style: { stroke: "#CBD5E1", strokeDasharray: "4 4", strokeWidth: 1.5 },
          });
        }
      }
    }

    return { nodes: outNodes, edges: outEdges };
  }, [state.agents, task, showTests, minScore]);

  return (
    <div className="h-[510px] w-full bg-[#FAFBFC]">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        onNodeClick={(_e, node) => onSelectAgent(node.id)}
      >
        <Background color="#D0D5DD" gap={20} size={1} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
