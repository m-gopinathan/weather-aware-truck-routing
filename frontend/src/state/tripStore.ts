import { create } from "zustand";
import type { AnalyzeResponse, HeatmapResponse, Place } from "../api/types";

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
  hoveredRouteId: string | null;
  hour: number;
  showHeatmap: boolean;
  flyToTarget: FlyToTarget | null;

  setEndpoints: (origin: Place, destination: Place) => void;
  setIsAnalyzing: (analyzing: boolean) => void;
  setResult: (result: AnalyzeResponse) => void;
  setHeatmap: (heatmap: HeatmapResponse | null) => void;
  setHeatmapLoading: (loading: boolean) => void;
  setHeatmapError: (error: string | null) => void;
  selectRoute: (routeId: string) => void;
  hoverRoute: (routeId: string | null) => void;
  setHour: (hour: number) => void;
  setShowHeatmap: (show: boolean) => void;
  flyTo: (lng: number, lat: number, zoom?: number) => void;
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
  hoveredRouteId: null,
  hour: 0,
  showHeatmap: true,
  flyToTarget: null,

  setEndpoints: (origin, destination) => set({ origin, destination }),
  setIsAnalyzing: (isAnalyzing) => set({ isAnalyzing }),
  setResult: (result) =>
    set({
      result,
      selectedRouteId:
        result.recommendation.best_id || result.routes[0]?.id || null,
      hour: 0,
    }),
  setHeatmap: (heatmap) => set({ heatmap, heatmapError: null }),
  setHeatmapLoading: (heatmapLoading) => set({ heatmapLoading }),
  setHeatmapError: (heatmapError) => set({ heatmapError }),
  selectRoute: (selectedRouteId) => set({ selectedRouteId }),
  hoverRoute: (hoveredRouteId) => set({ hoveredRouteId }),
  setHour: (hour) => set({ hour: Math.max(0, Math.min(48, Math.round(hour))) }),
  setShowHeatmap: (showHeatmap) => set({ showHeatmap }),
  flyTo: (lng, lat, zoom) =>
    set({ flyToTarget: { lng, lat, zoom, ts: Date.now() } }),
}));
