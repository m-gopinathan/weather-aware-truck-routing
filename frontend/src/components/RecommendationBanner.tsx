import { AlertOctagon, AlertTriangle, CheckCircle2 } from "lucide-react";
import type { Recommendation, RouteOption } from "../api/types";

interface RecommendationBannerProps {
  recommendation: Recommendation;
  routes: RouteOption[];
  notices: string[];
}

export function RecommendationBanner({
  recommendation,
  routes,
  notices,
}: RecommendationBannerProps) {
  const bestRoute = routes.find((r) => r.id === recommendation.best_id);

  return (
    <div className="flex flex-col gap-2">
      <div
        className={`rounded-md border p-3 ${
          recommendation.all_blocked
            ? "border-red-500/50 bg-red-950/50 text-red-100"
            : "border-emerald-500/40 bg-emerald-950/40 text-emerald-100"
        }`}
        role="status"
      >
        <div className="flex items-start gap-2">
          {recommendation.all_blocked ? (
            <AlertOctagon className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
          ) : (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
          )}
          <div>
            <div className="text-xs font-bold">
              {recommendation.all_blocked
                ? "No route meets the safety criteria. Consider delaying departure."
                : `Recommended: ${bestRoute?.summary ?? recommendation.best_id}`}
            </div>
            <div className="mt-0.5 text-[11px] opacity-90">
              {recommendation.reason}
            </div>
          </div>
        </div>
      </div>

      {notices.map((msg) => (
        <div
          key={msg}
          className="flex items-start gap-2 rounded-md border border-amber-500/40 bg-amber-950/40 px-2.5 py-2 text-[11px] text-amber-200"
          role="note"
        >
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
          <span>{msg}</span>
        </div>
      ))}
    </div>
  );
}
