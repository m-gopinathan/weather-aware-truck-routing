import { AlertTriangle, Loader2, Pause, Play } from "lucide-react";
import { useEffect, useState } from "react";
import { formatLocalTime } from "../lib/format";
import { useTripStore } from "../state/tripStore";

export function TimeSlider() {
  const {
    result,
    selectedRouteId,
    heatmap,
    heatmapLoading,
    heatmapError,
    hour,
    layer,
    showHeatmap,
    setHour,
    setShowHeatmap,
  } = useTripStore();

  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    setPlaying(false);
  }, [result]);

  useEffect(() => {
    if (!playing) return;
    const id = window.setInterval(() => {
      const next = useTripStore.getState().hour + 1;
      if (next > 48) {
        setPlaying(false);
      } else {
        setHour(next);
      }
    }, 400);
    return () => window.clearInterval(id);
  }, [playing, setHour]);

  if (!result) return null;

  const baseIso = heatmap?.start ?? result.routes[0]?.departure;
  const baseMs = baseIso ? new Date(baseIso).getTime() : 0;
  const currentIso = baseMs
    ? new Date(baseMs + hour * 3600 * 1000).toISOString()
    : "";
  const timeLabel = currentIso ? formatLocalTime(currentIso) : "";
  const isHourUnavailable = heatmap?.unavailable_hours?.includes(hour) ?? false;

  const selectedRoute =
    result.routes.find((r) => r.id === selectedRouteId) ?? result.routes[0];
  const depHr =
    baseMs && selectedRoute
      ? Math.max(
          0,
          Math.min(
            48,
            (new Date(selectedRoute.departure).getTime() - baseMs) / 3600000,
          ),
        )
      : 0;
  const arrHr =
    baseMs && selectedRoute
      ? Math.max(
          0,
          Math.min(
            48,
            (new Date(selectedRoute.arrival).getTime() - baseMs) / 3600000,
          ),
        )
      : 0;

  return (
    <div
      className="absolute bottom-7 left-1/2 z-10 flex w-[min(540px,calc(100%-24px))] -translate-x-1/2 flex-col gap-1.5 rounded-lg border border-[#263142] bg-[#131922]/95 px-3.5 py-2.5 shadow-xl backdrop-blur"
      role="region"
      aria-label="48-hour forecast slider"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-semibold text-slate-100">
            Forecast time:{" "}
            <span className="text-teal-300">
              {timeLabel} (+{hour} h)
            </span>
          </span>
          <span className="rounded bg-[#1b2432] px-1.5 py-0.5 text-[10px] font-medium text-slate-300 uppercase">
            {layer}
          </span>
        </div>

        <label className="flex cursor-pointer items-center gap-1.5 text-[11px] font-medium text-slate-300">
          <input
            type="checkbox"
            checked={showHeatmap}
            onChange={(e) => setShowHeatmap(e.target.checked)}
            className="accent-teal-400"
          />
          <span>Layer</span>
        </label>
      </div>

      {heatmapLoading && (
        <div className="flex items-center gap-1.5 text-[11px] text-teal-300">
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
          <span>Loading 48h corridor forecast...</span>
        </div>
      )}

      {heatmapError && (
        <div className="text-[11px] text-red-300">{heatmapError}</div>
      )}

      {isHourUnavailable && (
        <div
          className="flex items-center gap-1.5 rounded bg-amber-950/60 px-2 py-1 text-[11px] text-amber-200"
          role="status"
        >
          <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-400" />
          <span>
            Weather forecast unavailable for +{hour} h (outside Open-Meteo
            window).
          </span>
        </div>
      )}

      {heatmap && (
        <>
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => {
                if (!playing && hour >= 48) setHour(0);
                setPlaying((p) => !p);
              }}
              aria-label={playing ? "Pause forecast playback" : "Play forecast"}
              className="flex h-7 w-7 shrink-0 items-center justify-center rounded border border-[#263142] bg-[#0f141c] text-slate-200 hover:border-teal-400 hover:text-teal-300"
            >
              {playing ? (
                <Pause className="h-3.5 w-3.5" />
              ) : (
                <Play className="h-3.5 w-3.5" />
              )}
            </button>

            <div className="relative flex flex-1 items-center">
              <input
                type="range"
                min={0}
                max={48}
                step={1}
                value={hour}
                onChange={(e) => {
                  setPlaying(false);
                  setHour(Number(e.target.value));
                }}
                aria-label="Forecast hour offset"
                aria-valuetext={`${timeLabel}, plus ${hour} hours`}
                className="w-full cursor-pointer accent-teal-400"
              />
              {/* Selected route departure & arrival markers */}
              <div
                className="pointer-events-none absolute -bottom-1.5 h-1.5 w-0.5 bg-emerald-400"
                style={{ left: `${(depHr / 48) * 100}%` }}
                title="Route departure"
              />
              <div
                className="pointer-events-none absolute -bottom-1.5 h-1.5 w-0.5 bg-amber-400"
                style={{ left: `${(arrHr / 48) * 100}%` }}
                title="Route arrival"
              />
            </div>

            <span className="text-[11px] font-semibold text-slate-400">
              48h
            </span>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-400">
            <span>
              Slider shows corridor forecast at selected hour; checkpoints use
              each stop&apos;s ETA.
            </span>
            {selectedRoute && (
              <span>
                Dep +{depHr.toFixed(0)}h · Arr +{arrHr.toFixed(1)}h
              </span>
            )}
          </div>
        </>
      )}
    </div>
  );
}
