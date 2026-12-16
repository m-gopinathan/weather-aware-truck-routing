import { useEffect, useState } from "react";
import { formatLocalTime } from "../lib/format";
import { useTripStore } from "../state/tripStore";

export function TimeSlider() {
  const {
    result,
    heatmap,
    heatmapLoading,
    heatmapError,
    hour,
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
  const currentIso = baseIso
    ? new Date(new Date(baseIso).getTime() + hour * 3600 * 1000).toISOString()
    : "";
  const timeLabel = currentIso ? formatLocalTime(currentIso) : "";

  return (
    <div
      className="time-slider-card"
      role="region"
      aria-label="48-hour forecast"
    >
      <div className="time-slider-top">
        <div className="time-slider-title">
          <strong>Corridor Weather</strong>
          {timeLabel && (
            <span className="time-label">
              {timeLabel} (+{hour}h)
            </span>
          )}
        </div>

        <label className="heatmap-toggle">
          <input
            type="checkbox"
            checked={showHeatmap}
            onChange={(e) => setShowHeatmap(e.target.checked)}
          />
          <span>Heatmap</span>
        </label>
      </div>

      {heatmapLoading && (
        <div className="slider-status">Loading 48h corridor heatmap...</div>
      )}
      {heatmapError && (
        <div className="slider-status slider-error">{heatmapError}</div>
      )}

      {heatmap && (
        <div className="time-slider-controls">
          <button
            type="button"
            className="play-btn"
            onClick={() => {
              if (!playing && hour >= 48) setHour(0);
              setPlaying((p) => !p);
            }}
            aria-label={playing ? "Pause forecast playback" : "Play forecast"}
          >
            {playing ? "Pause" : "Play"}
          </button>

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
            className="hour-range"
          />

          <span className="hour-bounds">48h</span>
        </div>
      )}
    </div>
  );
}
