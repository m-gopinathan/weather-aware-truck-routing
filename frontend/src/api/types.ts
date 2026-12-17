export interface Place {
  label: string;
  lat: number;
  lng: number;
}

export type IntervalOption = "auto" | "10" | "25" | "50";
export type WeatherLayerOption = "combined" | "wind" | "rain" | "snow";
export type MobileTabOption = "plan" | "routes" | "checkpoints";

export interface TripRequest {
  origin: Place;
  destination: Place;
  departure: string; // ISO8601 UTC
  load_lb: number;
  interval: IntervalOption;
}

export interface CheckpointWeather {
  wind_mph: number | null;
  rain_in_hr: number | null;
  snow_in_hr: number | null;
  temp_f: number | null;
  description: string;
  available: boolean;
}

export interface Checkpoint {
  id: string;
  route_id: string;
  index: number;
  mile: number;
  miles_to_destination: number;
  lat: number;
  lng: number;
  eta: string;
  cumulative_duration_s: number;
  weather: CheckpointWeather;
  base_level: number;
  level: number;
  reasons: string[];
}

export interface RiskSegment {
  level: number;
  coords: [number, number][];
}

export type RouteClassification = "SAFE" | "CAUTION" | "UNSAFE" | "INCOMPLETE";

export interface RouteMetrics {
  miles_by_level: Record<string, number>;
  severe_mi: number;
  high_mi: number;
  no_travel_mi: number;
  unknown_mi: number;
  avg_risk: number;
  classification: RouteClassification;
}

export interface RouteOption {
  id: string;
  name: string;
  summary: string;
  distance_mi: number;
  duration_s: number;
  departure: string;
  arrival: string;
  interval_mi: number;
  checkpoint_count: number;
  metrics: RouteMetrics;
  checkpoints: Checkpoint[];
  risk_segments: RiskSegment[];
}

export interface Recommendation {
  best_id: string;
  ranking: string[];
  reason: string;
  all_blocked: boolean;
  unsafe_ids: string[];
}

export interface TripSummary {
  origin: Place;
  destination: Place;
  departure: string;
  load_lb: number;
  interval_mi: "auto" | number;
  provider: string;
  forecast_coverage: {
    from: string | null;
    to: string | null;
    complete: boolean;
  };
}

export interface AnalyzeResponse {
  trip: TripSummary;
  routes: RouteOption[];
  recommendation: Recommendation;
  notices: string[];
}

export type HeatmapPointProperties = Record<string, number | null>;

export interface HeatmapResponse {
  start: string;
  hours: number;
  unavailable_hours: number[];
  geojson: GeoJSON.FeatureCollection<GeoJSON.Point, HeatmapPointProperties>;
}
