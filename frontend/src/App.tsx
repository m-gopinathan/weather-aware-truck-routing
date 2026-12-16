import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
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
          <div className="placeholder-summary">
            <strong>{result.routes.length} routes analyzed</strong> —
            Recommended: {result.recommendation.best_id} (
            {result.recommendation.reason})
          </div>
        )}
      </aside>

      <main className="map-pane">
        <div className="empty-map-state">
          <h2>Enter a trip to view routes and weather risk</h2>
          <p>Mapbox route layers and 48h heatmap will render here.</p>
        </div>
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
