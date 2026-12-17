import { useMutation } from "@tanstack/react-query";
import { AlertTriangle, RefreshCw, Route as RouteIcon } from "lucide-react";
import { useState } from "react";
import { ApiError, analyzeTrip, fetchHeatmap } from "../api/client";
import type { IntervalOption, Place, TripRequest } from "../api/types";
import {
  getLocalTimezoneLabel,
  toLocalDateTimeInputValue,
} from "../lib/format";
import { useTripStore } from "../state/tripStore";
import { PlaceInput } from "./PlaceInput";

const LOAD_PRESETS = [20000, 35000, 45000, 80000] as const;
const INTERVALS: { value: IntervalOption; label: string }[] = [
  { value: "auto", label: "Auto" },
  { value: "10", label: "10 mi" },
  { value: "25", label: "25 mi" },
  { value: "50", label: "50 mi" },
];

function defaultDepartureLocal(): string {
  const d = new Date(Date.now() + 24 * 60 * 60 * 1000);
  d.setHours(6, 0, 0, 0);
  return toLocalDateTimeInputValue(d);
}

export function TripForm() {
  const {
    setEndpoints,
    setIsAnalyzing,
    setResult,
    setHeatmap,
    setHeatmapLoading,
    setHeatmapError,
    setMobileTab,
  } = useTripStore();

  const [origin, setOrigin] = useState<Place | null>(null);
  const [destination, setDestination] = useState<Place | null>(null);
  const [departureLocal, setDepartureLocal] = useState(defaultDepartureLocal);
  const [loadText, setLoadText] = useState("45000");
  const [interval, setInterval] = useState<IntervalOption>("auto");
  const [formError, setFormError] = useState<string | null>(null);
  const [lastPayload, setLastPayload] = useState<TripRequest | null>(null);

  const tzLabel = getLocalTimezoneLabel();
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
      setMobileTab("routes");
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
      setFormError("Select an origin from the autocomplete dropdown.");
      return null;
    }
    if (!destination) {
      setFormError("Select a destination from the autocomplete dropdown.");
      return null;
    }
    const depDate = new Date(departureLocal);
    if (Number.isNaN(depDate.getTime())) {
      setFormError("Enter a valid departure date and time.");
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
    <form className="flex flex-col gap-3.5" onSubmit={handleSubmit} noValidate>
      <PlaceInput
        label="Origin"
        placeholder="Search city or terminal (min 3 chars)"
        value={origin}
        onChange={setOrigin}
      />

      <PlaceInput
        label="Destination"
        placeholder="Search city or terminal (min 3 chars)"
        value={destination}
        onChange={setDestination}
      />

      <div className="flex flex-col gap-1.5">
        <div className="flex items-center justify-between">
          <label
            className="text-xs font-semibold tracking-wide text-slate-300 uppercase"
            htmlFor="departure-input"
          >
            Departure
          </label>
          <span className="text-[11px] text-slate-400">{tzLabel}</span>
        </div>
        <input
          id="departure-input"
          type="datetime-local"
          className="w-full rounded-md border border-[#263142] bg-[#0f141c] px-2.5 py-2 text-sm text-slate-100 focus:border-teal-400 focus:outline-none"
          value={departureLocal}
          min={nowMin}
          max={maxDate}
          onChange={(e) => setDepartureLocal(e.target.value)}
        />
      </div>

      <div className="flex flex-col gap-1.5">
        <label
          className="text-xs font-semibold tracking-wide text-slate-300 uppercase"
          htmlFor="load-input"
        >
          Load Weight (1 – 80,000 lb)
        </label>
        <input
          id="load-input"
          type="number"
          min={1}
          max={80000}
          step={500}
          className="w-full rounded-md border border-[#263142] bg-[#0f141c] px-2.5 py-2 text-sm text-slate-100 focus:border-teal-400 focus:outline-none"
          value={loadText}
          onChange={(e) => setLoadText(e.target.value)}
        />
        <div
          className="flex flex-wrap gap-1.5"
          role="group"
          aria-label="Load presets"
        >
          {LOAD_PRESETS.map((preset) => (
            <button
              key={preset}
              type="button"
              className={`rounded border px-2.5 py-1 text-xs font-medium transition-colors ${
                Number(loadText) === preset
                  ? "border-teal-400 bg-teal-500/20 text-teal-200"
                  : "border-[#263142] bg-[#0f141c] text-slate-300 hover:border-slate-500"
              }`}
              onClick={() => setLoadText(String(preset))}
            >
              {(preset / 1000).toFixed(0)}k lb
            </button>
          ))}
        </div>
      </div>

      <div className="flex flex-col gap-1.5">
        <span className="text-xs font-semibold tracking-wide text-slate-300 uppercase">
          Checkpoint Interval
        </span>
        <div
          className="grid grid-cols-4 overflow-hidden rounded-md border border-[#263142] bg-[#0f141c]"
          role="group"
          aria-label="Checkpoint interval"
        >
          {INTERVALS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              className={`border-r border-[#263142] py-2 text-xs font-medium transition-colors last:border-r-0 ${
                interval === opt.value
                  ? "bg-teal-500 text-slate-950 font-semibold"
                  : "text-slate-300 hover:bg-[#1b2432]"
              }`}
              onClick={() => setInterval(opt.value)}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {errMessage && (
        <div
          className="flex items-start justify-between gap-2 rounded-md border border-red-500/40 bg-red-950/50 p-2.5 text-xs text-red-200"
          role="alert"
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
            <span>{errMessage}</span>
          </div>
          {apiErr?.retryable && lastPayload && (
            <button
              type="button"
              className="flex shrink-0 items-center gap-1 rounded border border-red-400/50 bg-red-900/40 px-2 py-1 text-[11px] font-semibold text-red-100 hover:bg-red-800/50"
              onClick={() => mutation.mutate(lastPayload)}
            >
              <RefreshCw className="h-3 w-3" />
              Retry
            </button>
          )}
        </div>
      )}

      <button
        type="submit"
        disabled={mutation.isPending}
        className="flex w-full items-center justify-center gap-2 rounded-md bg-teal-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition-colors hover:bg-teal-400 disabled:cursor-not-allowed disabled:opacity-60"
      >
        <RouteIcon className="h-4 w-4" />
        {mutation.isPending ? "Generating Routes..." : "Generate Routes"}
      </button>

      <p className="text-[11px] leading-relaxed text-slate-400">
        Routes are advisory only and not guaranteed compliant with all truck
        restrictions. OSRM fallback routes are car-based (1.12× duration).
      </p>
    </form>
  );
}
