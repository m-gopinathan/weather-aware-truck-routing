import type { RouteClassification, RouteOption } from "../api/types";
import { formatDuration, formatLocalTime } from "../lib/format";
import {
  RISK_COLORS,
  RISK_KEYS,
  RISK_NAMES,
  UNKNOWN_RISK_COLOR,
} from "../lib/risk";
import { useTripStore } from "../state/tripStore";

interface RouteCardsProps {
  routes: RouteOption[];
  bestId: string;
}

const CLASSIFICATION_STYLES: Record<RouteClassification, string> = {
  SAFE: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  CAUTION: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  UNSAFE: "bg-red-500/20 text-red-300 border-red-500/40",
  INCOMPLETE: "bg-slate-600/30 text-slate-300 border-slate-500/40",
};

export function RouteCards({ routes, bestId }: RouteCardsProps) {
  const { selectedRouteId, selectRoute, hoverRoute } = useTripStore();

  return (
    <div
      className="flex flex-col gap-2"
      role="list"
      aria-label="Route comparison cards"
    >
      {routes.map((route) => {
        const isSelected = route.id === selectedRouteId;
        const isBest = route.id === bestId;
        const totalMi = Math.max(1, route.distance_mi);

        return (
          <div
            key={route.id}
            role="listitem"
            tabIndex={0}
            className={`cursor-pointer rounded-md border p-3 transition-colors focus:ring-2 focus:ring-teal-400 focus:outline-none ${
              isSelected
                ? "border-teal-400 bg-[#1b2432]"
                : "border-[#263142] bg-[#0f141c] hover:border-slate-500"
            }`}
            onClick={() => selectRoute(route.id)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                selectRoute(route.id);
              }
            }}
            onMouseEnter={() => hoverRoute(route.id)}
            onMouseLeave={() => hoverRoute(null)}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <span className="text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
                  {route.name}
                </span>
                <div className="truncate text-xs font-bold text-slate-100">
                  {route.summary}
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-1">
                {isBest && (
                  <span className="rounded-full border border-teal-400/50 bg-teal-500/20 px-2 py-0.5 text-[10px] font-bold text-teal-300">
                    Recommended
                  </span>
                )}
                <span
                  className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${CLASSIFICATION_STYLES[route.metrics.classification]}`}
                >
                  {route.metrics.classification}
                </span>
              </div>
            </div>

            <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-slate-300">
              <span>{route.distance_mi} mi</span>
              <span>{formatDuration(route.duration_s)}</span>
              <span className="text-slate-400">
                ETA {formatLocalTime(route.arrival)}
              </span>
            </div>

            <div
              className="my-2 flex h-2 w-full overflow-hidden rounded-full bg-[#1e293b]"
              aria-label="Miles by weather risk level"
            >
              {RISK_KEYS.map((key, idx) => {
                const miles = route.metrics.miles_by_level[key] ?? 0;
                const pct = (miles / totalMi) * 100;
                if (pct <= 0) return null;
                const bg =
                  key === "UNKNOWN" ? UNKNOWN_RISK_COLOR : RISK_COLORS[idx];
                const label = key === "UNKNOWN" ? "Unknown" : RISK_NAMES[idx];
                return (
                  <div
                    key={key}
                    style={{ width: `${pct}%`, backgroundColor: bg }}
                    title={`${label}: ${miles} mi`}
                  />
                );
              })}
            </div>

            <div className="flex flex-wrap gap-1.5 text-[11px]">
              {route.metrics.no_travel_mi > 0 && (
                <span className="rounded bg-red-950/70 px-1.5 py-0.5 font-semibold text-red-300">
                  No Travel {route.metrics.no_travel_mi} mi
                </span>
              )}
              {route.metrics.unknown_mi > 0 && (
                <span className="rounded bg-slate-800 px-1.5 py-0.5 font-semibold text-slate-300">
                  Unknown {route.metrics.unknown_mi} mi
                </span>
              )}
              <span className="rounded bg-[#161e29] px-1.5 py-0.5 text-slate-300">
                Severe {route.metrics.severe_mi} mi
              </span>
              <span className="rounded bg-[#161e29] px-1.5 py-0.5 text-slate-300">
                High {route.metrics.high_mi} mi
              </span>
              <span className="rounded bg-[#161e29] px-1.5 py-0.5 text-slate-300">
                Avg {route.metrics.avg_risk.toFixed(1)}
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
