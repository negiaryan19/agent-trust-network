import {
  Bar,
  BarChart,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { TrustEvent } from "../types/relay";

export function TrustDeltaChart({ events }: { events: TrustEvent[] }) {
  if (!events.length) {
    return (
      <div className="empty-state text-sm text-[#667085]">
        <div aria-hidden="true" className="h-12 flex justify-center items-end gap-2 mb-4"><span className="w-5 h-4 bg-indigo-100 rounded-t" /><span className="w-5 h-7 bg-indigo-200 rounded-t" /><span className="w-5 h-11 bg-indigo-300 rounded-t" /><span className="w-5 h-8 bg-indigo-200 rounded-t" /></div>
        <strong className="block text-[#475467] mb-1">Reputation starts with evidence.</strong>
        Approve a verified task to see the first trust changes here.
      </div>
    );
  }

  const data = events
    .slice(0, 8)
    .reverse()
    .map((e, i) => ({
      name: `${e.agent_name} #${i + 1}`,
      shortName: e.agent_name,
      delta: e.delta,
      detail: `${e.capability}: ${e.previous_score} → ${e.new_score} (${e.delta >= 0 ? "+" : ""}${e.delta})`,
    }));

  return (
    <div className="h-[190px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 8, left: -18, bottom: 4 }}>
          <XAxis
            dataKey="shortName"
            tick={{ fontSize: 11, fill: "#667085" }}
            axisLine={{ stroke: "#E4E7EC" }}
            tickLine={false}
          />
          <YAxis
            tick={{ fontSize: 11, fill: "#667085" }}
            axisLine={false}
            tickLine={false}
          />
          <ReferenceLine y={0} stroke="#D0D5DD" />
          <Tooltip
            formatter={(_value: any, _name: any, item: any) => [
              item.payload.detail,
              "Trust Change",
            ]}
            contentStyle={{
              borderRadius: 10,
              border: "1px solid #E4E7EC",
              fontSize: 12,
              boxShadow: "0 4px 12px rgba(16,24,40,0.08)",
            }}
          />
          <Bar dataKey="delta" radius={[5, 5, 5, 5]} maxBarSize={42}>
            {data.map((entry, idx) => (
              <Cell
                key={idx}
                fill={entry.delta >= 0 ? "#059669" : "#DC2626"}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
