import type { RouteOption } from "../api/types";
import { formatDuration, formatLocalTime } from "../lib/format";
import { RISK_COLORS, RISK_KEYS, RISK_NAMES } from "../lib/risk";
import { useTripStore } from "../state/tripStore";

interface RouteCardsProps {
  routes: RouteOption[];
  bestId: string;
}

export function RouteCards({ routes, bestId }: RouteCardsProps) {
  const { selectedRouteId, selectRoute, hoverRoute } = useTripStore();

  return (
    <div className="route-cards" role="list" aria-label="Route options">
      {routes.map((route) => {
        const isSelected = route.id === selectedRouteId;
        const isBest = route.id === bestId;
        const totalMi = Math.max(1, route.distance_mi);

        return (
          <div
            key={route.id}
            role="listitem"
            tabIndex={0}
            className={`route-card ${isSelected ? "selected" : ""}`}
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
            <div className="route-card-top">
              <strong className="route-summary">{route.summary}</strong>
              {isBest && <span className="rec-badge">Recommended</span>}
            </div>

            <div className="route-meta">
              <span>{route.distance_mi} mi</span>
              <span>{formatDuration(route.duration_s)}</span>
              <span>ETA {formatLocalTime(route.arrival)}</span>
            </div>

            <div className="risk-bar" aria-label="Miles by weather risk level">
              {RISK_KEYS.map((key, idx) => {
                const miles = route.metrics.miles_by_level[key] ?? 0;
                const pct = (miles / totalMi) * 100;
                if (pct <= 0) return null;
                return (
                  <div
                    key={key}
                    className="risk-bar-seg"
                    style={{
                      width: `${pct}%`,
                      backgroundColor: RISK_COLORS[idx],
                    }}
                    title={`${RISK_NAMES[idx]}: ${miles} mi`}
                  />
                );
              })}
            </div>

            <div className="route-badges">
              {route.metrics.no_travel_mi > 0 && (
                <span className="stat-badge stat-notravel">
                  No Travel {route.metrics.no_travel_mi} mi
                </span>
              )}
              <span className="stat-badge">
                Severe {route.metrics.severe_mi} mi
              </span>
              <span className="stat-badge">
                High {route.metrics.high_mi} mi
              </span>
              <span className="stat-badge">
                Avg {route.metrics.avg_risk.toFixed(1)}
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
