export interface Place {
  label: string;
  lat: number;
  lng: number;
}

export type IntervalOption = "auto" | "10" | "25" | "50";

export interface TripRequest {
  origin: Place;
  destination: Place;
  departure: string; // ISO8601 UTC
  load_lb: number;
  interval: IntervalOption;
}

export interface Checkpoint {
  mile: number;
  lat: number;
  lng: number;
  eta: string;
  wind_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
  level: number;
  reasons: string[];
}

export interface RiskSegment {
  level: number;
  coords: [number, number][];
}

export interface RouteMetrics {
  miles_by_level: Record<string, number>;
  severe_mi: number;
  high_mi: number;
  no_travel_mi: number;
  avg_risk: number;
}

export interface RouteOption {
  id: string;
  summary: string;
  distance_mi: number;
  duration_s: number;
  departure: string;
  arrival: string;
  interval_mi: number;
  metrics: RouteMetrics;
  checkpoints: Checkpoint[];
  risk_segments: RiskSegment[];
}

export interface Recommendation {
  best_id: string;
  ranking: string[];
  reason: string;
  all_blocked: boolean;
}

export interface AnalyzeResponse {
  routes: RouteOption[];
  recommendation: Recommendation;
  notice?: string;
}

export interface HeatmapPointProperties {
  [key: `h${number}`]: number;
}

export interface HeatmapResponse {
  start: string;
  hours: number;
  geojson: GeoJSON.FeatureCollection<GeoJSON.Point, HeatmapPointProperties>;
}
