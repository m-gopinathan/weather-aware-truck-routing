import { useState } from "react";
import type { Checkpoint } from "../api/types";
import { formatLocalTime } from "../lib/format";
import { getRiskMeta } from "../lib/risk";
import { useTripStore } from "../state/tripStore";

const ROW_HEIGHT = 36;
const VIEWPORT_HEIGHT = 300;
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
  const flyTo = useTripStore((s) => s.flyTo);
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
    <section className="cp-section" aria-label="Route checkpoints">
      <div className="cp-section-header">
        <h3>Checkpoints ({checkpoints.length})</h3>
        <span className="cp-route-hint">{routeSummary}</span>
      </div>

      <div
        className="cp-table-scroll"
        style={{ maxHeight: `${VIEWPORT_HEIGHT}px` }}
        onScroll={
          shouldVirtualize
            ? (e) => setScrollTop(e.currentTarget.scrollTop)
            : undefined
        }
      >
        <table className="cp-table">
          <thead>
            <tr>
              <th>Mile</th>
              <th>ETA (Local)</th>
              <th>Wind</th>
              <th>Rain</th>
              <th>Snow</th>
              <th>Risk</th>
            </tr>
          </thead>
          <tbody>
            {topPad > 0 && (
              <tr style={{ height: `${topPad}px` }} aria-hidden="true">
                <td colSpan={6} />
              </tr>
            )}
            {visibleRows.map((cp) => {
              const meta = getRiskMeta(cp.level);
              return (
                <tr
                  key={`${cp.mile}-${cp.eta}`}
                  className="cp-row"
                  onClick={() => flyTo(cp.lng, cp.lat, 9)}
                  title="Click to focus checkpoint on map"
                >
                  <td>{cp.mile}</td>
                  <td>{formatLocalTime(cp.eta)}</td>
                  <td>{cp.wind_mph}</td>
                  <td>{cp.rain_in_hr}</td>
                  <td>{cp.snow_in_hr}</td>
                  <td>
                    <span
                      className="risk-pill"
                      style={{
                        backgroundColor: meta.color,
                        color: meta.textColor,
                      }}
                    >
                      {meta.name}
                    </span>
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
