import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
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

function RouterWorkspace() {
  const result = useTripStore((s) => s.result);
  const selectedRouteId = useTripStore((s) => s.selectedRouteId);

  const selectedRoute =
    result?.routes.find((r) => r.id === selectedRouteId) ??
    result?.routes[0] ??
    null;

  return (
    <div className="app-shell">
      <aside className="side-panel">
        <header className="app-header">
          <h1>Truck Weather Router</h1>
          <p className="subtitle">
            Compare routes by wind, rain, snow, and load weight.
          </p>
        </header>

        <TripForm />

        {result && (
          <>
            <RecommendationBanner
              recommendation={result.recommendation}
              routes={result.routes}
              notice={result.notice}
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
        )}

        <Legend />
      </aside>

      <main className="map-pane">
        <MapView />
      </main>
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
