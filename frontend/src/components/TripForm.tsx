import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, analyzeTrip, fetchHeatmap } from "../api/client";
import type { IntervalOption, Place, TripRequest } from "../api/types";
import { toLocalDateTimeInputValue } from "../lib/format";
import { useTripStore } from "../state/tripStore";
import { PlaceInput } from "./PlaceInput";

const LOAD_PRESETS = [20000, 35000, 45000, 80000] as const;
const INTERVALS: { value: IntervalOption; label: string }[] = [
  { value: "auto", label: "Auto" },
  { value: "10", label: "10 mi" },
  { value: "25", label: "25 mi" },
  { value: "50", label: "50 mi" },
];

export function TripForm() {
  const {
    setEndpoints,
    setIsAnalyzing,
    setResult,
    setHeatmap,
    setHeatmapLoading,
    setHeatmapError,
  } = useTripStore();

  const [origin, setOrigin] = useState<Place | null>(null);
  const [destination, setDestination] = useState<Place | null>(null);
  const [departureLocal, setDepartureLocal] = useState(() =>
    toLocalDateTimeInputValue(new Date(Date.now() + 60 * 60 * 1000)),
  );
  const [loadText, setLoadText] = useState("45000");
  const [interval, setInterval] = useState<IntervalOption>("auto");
  const [formError, setFormError] = useState<string | null>(null);
  const [lastPayload, setLastPayload] = useState<TripRequest | null>(null);

  const nowMin = toLocalDateTimeInputValue(new Date());
  const maxDate = toLocalDateTimeInputValue(
    new Date(Date.now() + 14 * 24 * 60 * 60 * 1000),
  );

  const mutation = useMutation({
    mutationFn: (payload: TripRequest) => {
      setIsAnalyzing(true);
      return analyzeTrip(payload);
    },
    onSettled: () => setIsAnalyzing(false),
    onSuccess: (data, payload) => {
      setEndpoints(payload.origin, payload.destination);
      setResult(data);
      setHeatmap(null);
      setHeatmapError(null);
      setHeatmapLoading(true);
      fetchHeatmap(payload)
        .then((hm) => setHeatmap(hm))
        .catch((err: unknown) => {
          const msg =
            err instanceof Error ? err.message : "Unable to load heatmap";
          setHeatmapError(msg);
        })
        .finally(() => setHeatmapLoading(false));
    },
  });

  const validateAndBuild = (): TripRequest | null => {
    if (!origin) {
      setFormError("Please select an origin from the autocomplete dropdown.");
      return null;
    }
    if (!destination) {
      setFormError(
        "Please select a destination from the autocomplete dropdown.",
      );
      return null;
    }
    const depDate = new Date(departureLocal);
    if (Number.isNaN(depDate.getTime())) {
      setFormError("Please enter a valid departure date and time.");
      return null;
    }
    const loadNum = Number(loadText);
    if (!Number.isInteger(loadNum) || loadNum < 1 || loadNum > 80000) {
      setFormError(
        "Load weight must be a whole number between 1 and 80,000 lb.",
      );
      return null;
    }
    setFormError(null);
    return {
      origin,
      destination,
      departure: depDate.toISOString(),
      load_lb: loadNum,
      interval,
    };
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const payload = validateAndBuild();
    if (!payload) return;
    setLastPayload(payload);
    mutation.mutate(payload);
  };

  const apiErr = mutation.error instanceof ApiError ? mutation.error : null;
  const errMessage =
    formError ??
    (mutation.error instanceof Error ? mutation.error.message : null);

  return (
    <form className="trip-form" onSubmit={handleSubmit} noValidate>
      <PlaceInput
        label="Origin"
        placeholder="Search origin city (US / Canada)"
        value={origin}
        onChange={setOrigin}
      />

      <PlaceInput
        label="Destination"
        placeholder="Search destination city (US / Canada)"
        value={destination}
        onChange={setDestination}
      />

      <div className="field">
        <label className="field-label" htmlFor="departure-input">
          Departure (Local Time)
        </label>
        <input
          id="departure-input"
          type="datetime-local"
          className="text-input"
          value={departureLocal}
          min={nowMin}
          max={maxDate}
          onChange={(e) => setDepartureLocal(e.target.value)}
        />
      </div>

      <div className="field">
        <label className="field-label" htmlFor="load-input">
          Load Weight (1 – 80,000 lb)
        </label>
        <input
          id="load-input"
          type="number"
          min={1}
          max={80000}
          step={500}
          className="text-input"
          value={loadText}
          onChange={(e) => setLoadText(e.target.value)}
        />
        <div className="preset-row" role="group" aria-label="Load presets">
          {LOAD_PRESETS.map((preset) => (
            <button
              key={preset}
              type="button"
              className={`chip-btn ${Number(loadText) === preset ? "active" : ""}`}
              onClick={() => setLoadText(String(preset))}
            >
              {(preset / 1000).toFixed(0)}k lb
            </button>
          ))}
        </div>
      </div>

      <div className="field">
        <span className="field-label">Checkpoint Interval</span>
        <div
          className="segmented-control"
          role="group"
          aria-label="Checkpoint interval"
        >
          {INTERVALS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              className={`seg-btn ${interval === opt.value ? "active" : ""}`}
              onClick={() => setInterval(opt.value)}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {errMessage && (
        <div className="error-card" role="alert">
          <span>{errMessage}</span>
          {apiErr?.retryable && lastPayload && (
            <button
              type="button"
              className="retry-btn"
              onClick={() => mutation.mutate(lastPayload)}
            >
              Retry
            </button>
          )}
        </div>
      )}

      <button
        type="submit"
        className="submit-btn"
        disabled={mutation.isPending}
      >
        {mutation.isPending ? "Analyzing Routes..." : "Analyze Routes"}
      </button>
    </form>
  );
}
