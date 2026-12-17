import type maplibregl from "maplibre-gl";
import { useDeferredValue } from "react";
import { Layer, Source } from "react-map-gl/maplibre";
import { useTripStore } from "../state/tripStore";

interface HeatmapLayerProps {
  beforeId?: string;
}

export function HeatmapLayer({ beforeId }: HeatmapLayerProps) {
  const heatmap = useTripStore((s) => s.heatmap);
  const hour = useTripStore((s) => s.hour);
  const layer = useTripStore((s) => s.layer);
  const showHeatmap = useTripStore((s) => s.showHeatmap);

  const deferredHour = useDeferredValue(hour);

  if (!heatmap) return null;

  const isHourUnavailable =
    heatmap.unavailable_hours?.includes(deferredHour) ?? false;

  let weightExpr: maplibregl.ExpressionSpecification;
  if (layer === "wind") {
    weightExpr = [
      "min",
      1,
      ["/", ["max", 0, ["to-number", ["get", `w${deferredHour}`], 0]], 55],
    ] as unknown as maplibregl.ExpressionSpecification;
  } else if (layer === "rain") {
    weightExpr = [
      "min",
      1,
      ["/", ["max", 0, ["to-number", ["get", `r${deferredHour}`], 0]], 1.0],
    ] as unknown as maplibregl.ExpressionSpecification;
  } else if (layer === "snow") {
    weightExpr = [
      "min",
      1,
      ["/", ["max", 0, ["to-number", ["get", `s${deferredHour}`], 0]], 3.0],
    ] as unknown as maplibregl.ExpressionSpecification;
  } else {
    weightExpr = [
      "/",
      ["max", 0, ["to-number", ["get", `h${deferredHour}`], 0]],
      4,
    ] as unknown as maplibregl.ExpressionSpecification;
  }

  return (
    <Source id="weather-heatmap-src" type="geojson" data={heatmap.geojson}>
      <Layer
        id="weather-heatmap-layer"
        type="heatmap"
        beforeId={beforeId}
        layout={{
          visibility: showHeatmap && !isHourUnavailable ? "visible" : "none",
        }}
        paint={{
          "heatmap-weight": weightExpr,
          "heatmap-intensity": [
            "interpolate",
            ["linear"],
            ["zoom"],
            3,
            0.85,
            8,
            1.6,
          ],
          "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 3, 20, 8, 40],
          "heatmap-color": [
            "interpolate",
            ["linear"],
            ["heatmap-density"],
            0,
            "rgba(255,255,255,0)",
            0.2,
            "#fff59d",
            0.45,
            "#ffb74d",
            0.7,
            "#e53935",
            1,
            "#4a0d0d",
          ],
          "heatmap-opacity": 0.75,
        }}
      />
    </Source>
  );
}
