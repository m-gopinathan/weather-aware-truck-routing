import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ShieldAlert } from "lucide-react";
import type { MobileTabOption } from "./api/types";
import { CheckpointTable } from "./components/CheckpointTable";
import { Legend } from "./components/Legend";
import { MapView } from "./components/MapView";
import { RecommendationBanner } from "./components/RecommendationBanner";
import { RouteCards } from "./components/RouteCards";
import { TripForm } from "./components/TripForm";
import { useTripStore } from "./state/tripStore";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: false,
      refetchOnWindowFocus: false,
    },
  },
});

const MOBILE_TABS: { id: MobileTabOption; label: string }[] = [
  { id: "plan", label: "Plan" },
  { id: "routes", label: "Routes" },
  { id: "checkpoints", label: "Checkpoints" },
];

function RightPanelSkeleton() {
  return (
    <div className="flex animate-pulse flex-col gap-3">
      <div className="h-14 rounded-md bg-[#1b2432]" />
      <div className="h-24 rounded-md bg-[#1b2432]" />
      <div className="h-24 rounded-md bg-[#1b2432]" />
      <div className="h-24 rounded-md bg-[#1b2432]" />
    </div>
  );
}

function RouterWorkspace() {
  const { result, isAnalyzing, selectedRouteId, mobileTab, setMobileTab } =
    useTripStore();

  const selectedRoute =
    result?.routes.find((r) => r.id === selectedRouteId) ??
    result?.routes[0] ??
    null;

  return (
    <div className="flex h-full w-full flex-col overflow-hidden bg-[#0c1015] text-slate-100 md:flex-row">
      {/* Desktop Left Panel: Shipment Form */}
      <aside className="hidden w-[360px] shrink-0 flex-col gap-4 overflow-y-auto border-r border-[#263142] bg-[#131922] p-4 md:flex">
        <header className="flex items-center gap-2.5 border-b border-[#263142] pb-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-teal-500/15 text-teal-400">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-bold tracking-tight text-slate-100">
              SPOTTER
            </h1>
            <p className="text-xs text-slate-400">
              Truck Weather &amp; Risk Intelligence
            </p>
          </div>
        </header>

        <TripForm />
      </aside>

      {/* Centre: Full-height MapLibre Map (always visible on mobile & desktop) */}
      <main className="relative min-h-[260px] flex-1 bg-[#0c1015]">
        <MapView />
      </main>

      {/* Desktop Right Panel: Recommendation, Route Cards, Checkpoints */}
      <aside className="hidden w-[380px] shrink-0 flex-col gap-3 overflow-y-auto border-l border-[#263142] bg-[#131922] p-4 md:flex">
        {isAnalyzing ? (
          <RightPanelSkeleton />
        ) : result ? (
          <>
            <RecommendationBanner
              recommendation={result.recommendation}
              routes={result.routes}
              notices={result.notices}
            />
            <RouteCards
              routes={result.routes}
              bestId={result.recommendation.best_id}
            />
            {selectedRoute && (
              <CheckpointTable
                checkpoints={selectedRoute.checkpoints}
                routeSummary={selectedRoute.summary}
              />
            )}
          </>
        ) : (
          <div className="rounded-md border border-[#263142] bg-[#0f141c] p-4 text-xs leading-relaxed text-slate-400">
            Enter an origin, destination, departure time, and load weight to
            compare up to 3 truck routes and 48-hour corridor weather risk.
          </div>
        )}
        <Legend />
      </aside>

      {/* Mobile Bottom Sheet with Tabs (Plan / Routes / Checkpoints) */}
      <section className="flex h-[46%] flex-col border-t border-[#263142] bg-[#131922] md:hidden">
        <div className="flex items-center justify-between border-b border-[#263142] px-3 py-2">
          <div className="flex items-center gap-1.5">
            <ShieldAlert className="h-4 w-4 text-teal-400" />
            <span className="text-xs font-bold tracking-tight">SPOTTER</span>
          </div>
          <div
            className="flex overflow-hidden rounded-md border border-[#263142] bg-[#0f141c]"
            role="tablist"
          >
            {MOBILE_TABS.map((t) => (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={mobileTab === t.id}
                onClick={() => setMobileTab(t.id)}
                className={`px-2.5 py-1 text-[11px] font-semibold ${
                  mobileTab === t.id
                    ? "bg-teal-500 text-slate-950"
                    : "text-slate-300"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-3">
          {mobileTab === "plan" && <TripForm />}

          {mobileTab === "routes" &&
            (isAnalyzing ? (
              <RightPanelSkeleton />
            ) : result ? (
              <div className="flex flex-col gap-3">
                <RecommendationBanner
                  recommendation={result.recommendation}
                  routes={result.routes}
                  notices={result.notices}
                />
                <RouteCards
                  routes={result.routes}
                  bestId={result.recommendation.best_id}
                />
                <Legend />
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                Generate routes in the Plan tab to compare options.
              </p>
            ))}

          {mobileTab === "checkpoints" &&
            (selectedRoute ? (
              <CheckpointTable
                checkpoints={selectedRoute.checkpoints}
                routeSummary={selectedRoute.summary}
              />
            ) : (
              <p className="text-xs text-slate-400">
                Select a route to inspect checkpoint forecasts.
              </p>
            ))}
        </div>
      </section>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <RouterWorkspace />
    </QueryClientProvider>
  );
}
