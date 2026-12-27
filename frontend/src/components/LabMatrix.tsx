import type { Catalogue, RelayTask } from "../types/relay";

export function LabMatrix({
  catalogue,
  task,
}: {
  catalogue: Catalogue;
  task: RelayTask | null;
}) {
  const slots = catalogue.slots || ["09:00", "10:00", "11:00"];
  const busy: Record<string, string> = {};
  for (const b of catalogue.bookings || []) {
    busy[`${b.room}|${b.slot}`] = b.id;
  }
  const acceptedProp = task?.accepted?.schedule?.body?.output;
  const rejectedProps = (task?.artifacts || [])
    .filter(
      (a) =>
        a.body.step === "schedule" &&
        (task?.blocked || []).includes(a.body.actor)
    )
    .map((a) => a.body.output);
  const activeProp = acceptedProp || task?.proposal?.body?.output;

  return (
    <div className="overflow-x-auto rounded-lg border border-[#E4E7EC]">
      <table className="w-full border-collapse text-xs">
        <thead>
          <tr className="bg-[#F9FAFB] text-[#667085]">
            <th className="text-left px-2.5 py-2 border-b border-r border-[#E4E7EC] font-semibold">
              Room
            </th>
            {slots.map((slot) => (
              <th
                key={slot}
                className="px-2 py-2 border-b border-r last:border-r-0 border-[#E4E7EC] font-semibold font-mono"
              >
                {slot}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {catalogue.rooms.map((room) => (
            <tr key={room.id} className="border-b last:border-b-0 border-[#E4E7EC]">
              <td className="px-2.5 py-2 bg-[#F9FAFB] border-r border-[#E4E7EC]">
                <div className="font-semibold text-[#101828]">Lab {room.id}</div>
                <div className="text-[10.5px] text-[#667085] leading-tight">
                  {room.capacity} seats · {room.equipment.join(", ")}
                </div>
              </td>
              {slots.map((slot) => {
                const bk = busy[`${room.id}|${slot}`];
                const isRejected = rejectedProps.some(
                  (p) => p.room === room.id && p.slot === slot
                );
                const isAccepted =
                  acceptedProp &&
                  acceptedProp.room === room.id &&
                  acceptedProp.slot === slot;
                const isPending =
                  !isAccepted &&
                  activeProp &&
                  activeProp.room === room.id &&
                  activeProp.slot === slot;

                if (isRejected) {
                  return (
                    <td
                      key={slot}
                      className="px-1.5 py-2 text-center font-mono text-[10.5px] font-bold whitespace-nowrap bg-red-50 text-red-700 ring-2 ring-inset ring-red-600 border-r last:border-r-0 border-[#E4E7EC]"
                    >
                      {bk ? `${bk} ✕` : "Rejected"}
                    </td>
                  );
                }
                if (isAccepted || isPending) {
                  return (
                    <td
                      key={slot}
                      className="px-1.5 py-2 text-center text-[10.5px] font-bold whitespace-nowrap bg-emerald-50 text-emerald-700 ring-2 ring-inset ring-emerald-600 border-r last:border-r-0 border-[#E4E7EC]"
                    >
                      {isAccepted ? "✓ Fit" : "Proposed"}
                    </td>
                  );
                }
                if (bk) {
                  return (
                    <td
                      key={slot}
                      className="px-1.5 py-2 text-center font-mono text-[11px] font-semibold whitespace-nowrap bg-slate-100 text-slate-600 border-r last:border-r-0 border-[#E4E7EC]"
                    >
                      {bk}
                    </td>
                  );
                }
                return (
                  <td
                    key={slot}
                    className="px-1.5 py-2 text-center text-[#98A2B3] whitespace-nowrap border-r last:border-r-0 border-[#E4E7EC]"
                  >
                    Open
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
