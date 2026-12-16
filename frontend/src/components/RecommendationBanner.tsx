import type { Recommendation, RouteOption } from "../api/types";

interface RecommendationBannerProps {
  recommendation: Recommendation;
  routes: RouteOption[];
  notice?: string;
}

export function RecommendationBanner({
  recommendation,
  routes,
  notice,
}: RecommendationBannerProps) {
  const bestRoute = routes.find((r) => r.id === recommendation.best_id);

  return (
    <div className="banner-stack">
      <div
        className={`rec-banner ${recommendation.all_blocked ? "rec-blocked" : "rec-ok"}`}
        role="status"
      >
        <div className="rec-title">
          {recommendation.all_blocked
            ? "All routes contain No Travel segments — consider delaying departure"
            : `Recommended: ${bestRoute?.summary ?? recommendation.best_id}`}
        </div>
        <div className="rec-reason">{recommendation.reason}</div>
      </div>

      {notice && (
        <div className="notice-banner" role="note">
          {notice}
        </div>
      )}
    </div>
  );
}
