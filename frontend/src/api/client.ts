import type {
  AnalyzeResponse,
  HeatmapResponse,
  Place,
  TripRequest,
} from "./types";

const API_BASE = (
  import.meta.env.VITE_API_URL || "http://localhost:8000"
).replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  retryable: boolean;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.retryable = status >= 500 || status === 0;
  }
}

function extractErrorMessage(body: unknown, fallback: string): string {
  if (!body || typeof body !== "object") return fallback;
  const obj = body as Record<string, unknown>;
  if (typeof obj.error === "string") return obj.error;
  if (typeof obj.detail === "string") return obj.detail;
  for (const val of Object.values(obj)) {
    if (Array.isArray(val) && typeof val[0] === "string") return val[0];
    if (typeof val === "string") return val;
    if (val && typeof val === "object") {
      const nested = extractErrorMessage(val, "");
      if (nested) return nested;
    }
  }
  return fallback;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...init,
    });
  } catch {
    throw new ApiError("Network error: unable to reach routing server.", 0);
  }

  let body: unknown = null;
  try {
    body = await resp.json();
  } catch {
    body = null;
  }

  if (!resp.ok) {
    throw new ApiError(
      extractErrorMessage(body, `Request failed (${resp.status})`),
      resp.status,
    );
  }

  return body as T;
}

export function geocodePlaces(query: string): Promise<Place[]> {
  const encoded = encodeURIComponent(query.trim());
  return requestJson<Place[]>(`/api/geocode/?q=${encoded}`);
}

export function analyzeTrip(payload: TripRequest): Promise<AnalyzeResponse> {
  return requestJson<AnalyzeResponse>("/api/analyze/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchHeatmap(payload: TripRequest): Promise<HeatmapResponse> {
  return requestJson<HeatmapResponse>("/api/heatmap/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
