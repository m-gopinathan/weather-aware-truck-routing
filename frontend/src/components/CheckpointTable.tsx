import { useState } from "react";
import type { Checkpoint } from "../api/types";
import { formatLocalTime } from "../lib/format";
import { getRiskMeta } from "../lib/risk";
import { useTripStore } from "../state/tripStore";

const ROW_HEIGHT = 40;
const VIEWPORT_HEIGHT = 320;
const VIRTUALIZE_THRESHOLD = 100;
const OVERSCAN = 6;

interface CheckpointTableProps {
  checkpoints: Checkpoint[];
  routeSummary: string;
}

export function CheckpointTable({
  checkpoints,
  routeSummary,
}: CheckpointTableProps) {
  const { selectedCheckpointId, selectCheckpoint, flyTo } = useTripStore();
  const [scrollTop, setScrollTop] = useState(0);

  const shouldVirtualize = checkpoints.length > VIRTUALIZE_THRESHOLD;
  const startIdx = shouldVirtualize
    ? Math.max(0, Math.floor(scrollTop / ROW_HEIGHT) - OVERSCAN)
    : 0;
  const visibleCount = shouldVirtualize
    ? Math.ceil(VIEWPORT_HEIGHT / ROW_HEIGHT) + OVERSCAN * 2
    : checkpoints.length;
  const endIdx = Math.min(checkpoints.length, startIdx + visibleCount);

  const visibleRows = checkpoints.slice(startIdx, endIdx);
  const topPad = shouldVirtualize ? startIdx * ROW_HEIGHT : 0;
  const bottomPad = shouldVirtualize
    ? Math.max(0, (checkpoints.length - endIdx) * ROW_HEIGHT)
    : 0;

  return (
    <section className="flex flex-col gap-1.5" aria-label="Route checkpoints">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="text-xs font-bold tracking-wide text-slate-200 uppercase">
          Checkpoints ({checkpoints.length})
        </h3>
        <span className="truncate text-[11px] text-slate-400">
          {routeSummary}
        </span>
      </div>

      <div
        className="overflow-auto rounded-md border border-[#263142] bg-[#0f141c]"
        style={{ maxHeight: `${VIEWPORT_HEIGHT}px` }}
        onScroll={
          shouldVirtualize
            ? (e) => setScrollTop(e.currentTarget.scrollTop)
            : undefined
        }
      >
        <table className="w-full border-collapse text-left text-[11px]">
          <thead className="sticky top-0 z-10 bg-[#161e29] text-slate-400">
            <tr className="border-b border-[#263142]">
              <th className="px-2 py-2 font-semibold">#</th>
              <th className="px-2 py-2 font-semibold">Mile</th>
              <th className="px-2 py-2 font-semibold">ETA (Local)</th>
              <th className="px-2 py-2 font-semibold">Weather</th>
              <th className="px-2 py-2 font-semibold">Base</th>
              <th className="px-2 py-2 font-semibold">Final</th>
            </tr>
          </thead>
          <tbody>
            {topPad > 0 && (
              <tr style={{ height: `${topPad}px` }} aria-hidden="true">
                <td colSpan={6} />
              </tr>
            )}
            {visibleRows.map((cp) => {
              const baseMeta = getRiskMeta(cp.base_level);
              const finalMeta = getRiskMeta(cp.level);
              const isSelected = cp.id === selectedCheckpointId;

              return (
                <tr
                  key={cp.id}
                  onClick={() => {
                    selectCheckpoint(cp.id);
                    flyTo(cp.lng, cp.lat, 8.5);
                  }}
                  title={
                    cp.reasons.length > 0
                      ? cp.reasons.join(" | ")
                      : "Click to focus checkpoint on map"
                  }
                  className={`cursor-pointer border-b border-[#1c2533] transition-colors ${
                    isSelected ? "bg-teal-500/15" : "hover:bg-[#1a2230]"
                  }`}
                >
                  <td className="px-2 py-2 text-slate-400">{cp.index + 1}</td>
                  <td className="px-2 py-2 whitespace-nowrap text-slate-200">
                    <div>{cp.mile}</div>
                    <div className="text-[10px] text-slate-500">
                      -{cp.miles_to_destination}
                    </div>
                  </td>
                  <td className="px-2 py-2 whitespace-nowrap text-slate-300">
                    {formatLocalTime(cp.eta)}
                  </td>
                  <td className="px-2 py-2 text-slate-300">
                    {cp.weather.available ? (
                      <div>
                        <div className="whitespace-nowrap">
                          {cp.weather.wind_mph} mph · {cp.weather.rain_in_hr}" R
                          · {cp.weather.snow_in_hr}" S
                        </div>
                        <div className="text-[10px] text-slate-400">
                          {cp.weather.description}
                          {cp.weather.temp_f !== null
                            ? ` (${cp.weather.temp_f}°F)`
                            : ""}
                        </div>
                      </div>
                    ) : (
                      <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-400">
                        Forecast unavailable
                      </span>
                    )}
                  </td>
                  <td className="px-2 py-2">
                    <span
                      className="inline-block rounded-full px-1.5 py-0.5 text-[10px] font-bold"
                      style={{
                        backgroundColor: baseMeta.color,
                        color: baseMeta.textColor,
                      }}
                    >
                      {baseMeta.name}
                    </span>
                  </td>
                  <td className="px-2 py-2">
                    <span
                      className="inline-block rounded-full px-1.5 py-0.5 text-[10px] font-bold"
                      style={{
                        backgroundColor: finalMeta.color,
                        color: finalMeta.textColor,
                        outline:
                          cp.level === 4 ? "1px solid #e2e8f0" : undefined,
                      }}
                    >
                      {finalMeta.name}
                    </span>
                    {cp.reasons.length > 0 && (
                      <div className="mt-0.5 max-w-[120px] truncate text-[10px] text-amber-300">
                        {cp.reasons[0]}
                      </div>
                    )}
                  </td>
                </tr>
              );
            })}
            {bottomPad > 0 && (
              <tr style={{ height: `${bottomPad}px` }} aria-hidden="true">
                <td colSpan={6} />
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
