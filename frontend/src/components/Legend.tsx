import { RISK_COLORS, RISK_NAMES, UNKNOWN_RISK_COLOR } from "../lib/risk";

export function Legend() {
  return (
    <div
      className="mt-auto rounded-md border border-[#263142] bg-[#0f141c] p-2.5"
      aria-label="Weather risk legend"
    >
      <div className="mb-1.5 text-[11px] font-semibold tracking-wide text-slate-300 uppercase">
        Risk Scale
      </div>
      <div className="flex flex-wrap gap-x-3 gap-y-1.5">
        {RISK_NAMES.map((name, idx) => (
          <div
            key={name}
            className="flex items-center gap-1.5 text-[11px] text-slate-300"
          >
            <span
              className="h-2.5 w-2.5 rounded-sm"
              style={{
                backgroundColor: RISK_COLORS[idx],
                outline: idx === 4 ? "1px solid #e2e8f0" : undefined,
              }}
            />
            <span>{name}</span>
          </div>
        ))}
        <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
          <span
            className="h-2.5 w-2.5 rounded-sm"
            style={{ backgroundColor: UNKNOWN_RISK_COLOR }}
          />
          <span>Unknown</span>
        </div>
      </div>
    </div>
  );
}
