import { create } from "zustand";
import type {
  AnalyzeResponse,
  HeatmapResponse,
  MobileTabOption,
  Place,
  WeatherLayerOption,
} from "../api/types";

export interface FlyToTarget {
  lng: number;
  lat: number;
  zoom?: number;
  ts: number;
}

interface TripState {
  origin: Place | null;
  destination: Place | null;
  result: AnalyzeResponse | null;
  isAnalyzing: boolean;
  heatmap: HeatmapResponse | null;
  heatmapLoading: boolean;
  heatmapError: string | null;
  selectedRouteId: string | null;
  selectedCheckpointId: string | null;
  hoveredRouteId: string | null;
  hour: number;
  layer: WeatherLayerOption;
  showCheckpoints: boolean;
  showHeatmap: boolean;
  mobileTab: MobileTabOption;
  flyToTarget: FlyToTarget | null;
  fitBoundsTs: number;

  setEndpoints: (origin: Place, destination: Place) => void;
  setIsAnalyzing: (analyzing: boolean) => void;
  setResult: (result: AnalyzeResponse) => void;
  setHeatmap: (heatmap: HeatmapResponse | null) => void;
  setHeatmapLoading: (loading: boolean) => void;
  setHeatmapError: (error: string | null) => void;
  selectRoute: (routeId: string) => void;
  selectCheckpoint: (checkpointId: string | null) => void;
  hoverRoute: (routeId: string | null) => void;
  setHour: (hour: number) => void;
  setLayer: (layer: WeatherLayerOption) => void;
  setShowCheckpoints: (show: boolean) => void;
  setShowHeatmap: (show: boolean) => void;
  setMobileTab: (tab: MobileTabOption) => void;
  flyTo: (lng: number, lat: number, zoom?: number) => void;
  triggerFitBounds: () => void;
}

export const useTripStore = create<TripState>((set) => ({
  origin: null,
  destination: null,
  result: null,
  isAnalyzing: false,
  heatmap: null,
  heatmapLoading: false,
  heatmapError: null,
  selectedRouteId: null,
  selectedCheckpointId: null,
  hoveredRouteId: null,
  hour: 0,
  layer: "combined",
  showCheckpoints: true,
  showHeatmap: true,
  mobileTab: "plan",
  flyToTarget: null,
  fitBoundsTs: 0,

  setEndpoints: (origin, destination) => set({ origin, destination }),
  setIsAnalyzing: (isAnalyzing) => set({ isAnalyzing }),
  setResult: (result) =>
    set({
      result,
      selectedRouteId:
        result.recommendation.best_id || result.routes[0]?.id || null,
      selectedCheckpointId: null,
      hour: 0,
      fitBoundsTs: Date.now(),
    }),
  setHeatmap: (heatmap) => set({ heatmap, heatmapError: null }),
  setHeatmapLoading: (heatmapLoading) => set({ heatmapLoading }),
  setHeatmapError: (heatmapError) => set({ heatmapError }),
  selectRoute: (selectedRouteId) =>
    set({ selectedRouteId, selectedCheckpointId: null }),
  selectCheckpoint: (selectedCheckpointId) => set({ selectedCheckpointId }),
  hoverRoute: (hoveredRouteId) => set({ hoveredRouteId }),
  setHour: (hour) => set({ hour: Math.max(0, Math.min(48, Math.round(hour))) }),
  setLayer: (layer) => set({ layer }),
  setShowCheckpoints: (showCheckpoints) => set({ showCheckpoints }),
  setShowHeatmap: (showHeatmap) => set({ showHeatmap }),
  setMobileTab: (mobileTab) => set({ mobileTab }),
  flyTo: (lng, lat, zoom) =>
    set({ flyToTarget: { lng, lat, zoom, ts: Date.now() } }),
  triggerFitBounds: () => set({ fitBoundsTs: Date.now() }),
}));
