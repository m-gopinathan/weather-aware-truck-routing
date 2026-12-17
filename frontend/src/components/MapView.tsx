import { Layers, LocateFixed, MapPin, RotateCcw } from "lucide-react";
import type maplibregl from "maplibre-gl";
import { useEffect, useMemo, useRef } from "react";
import Map, {
  Layer,
  Marker,
  NavigationControl,
  Popup,
  Source,
  type MapLayerMouseEvent,
  type MapRef,
} from "react-map-gl/maplibre";
import type { Checkpoint, RouteOption, WeatherLayerOption } from "../api/types";
import { formatDuration, formatLocalTime } from "../lib/format";
import { getRiskMeta, RISK_COLORS, UNKNOWN_RISK_COLOR } from "../lib/risk";
import { useTripStore } from "../state/tripStore";
import { HeatmapLayer } from "./HeatmapLayer";
import { TimeSlider } from "./TimeSlider";

const MAP_STYLE_URL =
  import.meta.env.VITE_MAP_STYLE_URL ||
  "https://tiles.openfreemap.org/styles/liberty";

const DEFAULT_VIEW = {
  longitude: -95.0,
  latitude: 38.5,
  zoom: 3.8,
};

const IDLE_ROUTE_COLORS = ["#38bdf8", "#a78bfa", "#fbbf24"] as const;

const LAYER_OPTIONS: { value: WeatherLayerOption; label: string }[] = [
  { value: "combined", label: "Combined" },
  { value: "wind", label: "Wind" },
  { value: "rain", label: "Rain" },
  { value: "snow", label: "Snow" },
];

const RISK_COLOR_EXPRESSION = [
  "match",
  ["get", "level"],
  -1,
  UNKNOWN_RISK_COLOR,
  0,
  RISK_COLORS[0],
  1,
  RISK_COLORS[1],
  2,
  RISK_COLORS[2],
  3,
  RISK_COLORS[3],
  4,
  RISK_COLORS[4],
  RISK_COLORS[0],
] as unknown as maplibregl.ExpressionSpecification;

function RouteLayers({
  route,
  routeIndex,
  isSelected,
  isHovered,
  showCheckpoints,
  selectedCheckpointId,
}: {
  route: RouteOption;
  routeIndex: number;
  isSelected: boolean;
  isHovered: boolean;
  showCheckpoints: boolean;
  selectedCheckpointId: string | null;
}) {
  const lineGeoJson = useMemo<GeoJSON.FeatureCollection<GeoJSON.LineString>>(
    () => ({
      type: "FeatureCollection",
      features: route.risk_segments.map((seg, idx) => ({
        type: "Feature",
        id: idx,
        geometry: {
          type: "LineString",
          coordinates: seg.coords,
        },
        properties: {
          level: seg.level,
          routeId: route.id,
        },
      })),
    }),
    [route.id, route.risk_segments],
  );

  const checkpointGeoJson = useMemo<GeoJSON.FeatureCollection<GeoJSON.Point>>(
    () => ({
      type: "FeatureCollection",
      features: route.checkpoints.map((cp, idx) => ({
        type: "Feature",
        id: idx,
        geometry: {
          type: "Point",
          coordinates: [cp.lng, cp.lat],
        },
        properties: {
          idx,
          cpId: cp.id,
          routeId: route.id,
          level: cp.level,
          mile: cp.mile,
        },
      })),
    }),
    [route.id, route.checkpoints],
  );

  const idleColor = IDLE_ROUTE_COLORS[routeIndex % IDLE_ROUTE_COLORS.length];
  const lineWidth = isSelected ? 6 : isHovered ? 4.5 : 3;
  const lineOpacity = isSelected ? 0.96 : isHovered ? 0.8 : 0.5;

  return (
    <>
      <Source id={`route-src-${route.id}`} type="geojson" data={lineGeoJson}>
        <Layer
          id={`route-casing-${route.id}`}
          type="line"
          layout={{ "line-cap": "round", "line-join": "round" }}
          paint={{
            "line-color": "#f8fafc",
            "line-width": lineWidth + 3,
            "line-opacity": isSelected ? 0.9 : 0.35,
          }}
        />
        <Layer
          id={`route-line-${route.id}`}
          type="line"
          layout={{ "line-cap": "round", "line-join": "round" }}
          paint={{
            "line-color": isSelected ? RISK_COLOR_EXPRESSION : idleColor,
            "line-width": lineWidth,
            "line-opacity": lineOpacity,
          }}
        />
      </Source>

      <Source
        id={`checkpoints-src-${route.id}`}
        type="geojson"
        data={checkpointGeoJson}
      >
        <Layer
          id={`checkpoints-circle-${route.id}`}
          type="circle"
          layout={{ visibility: showCheckpoints ? "visible" : "none" }}
          paint={{
            "circle-color": RISK_COLOR_EXPRESSION,
            "circle-radius": [
              "case",
              ["==", ["get", "cpId"], selectedCheckpointId ?? ""],
              9,
              isSelected ? 5.5 : 3.5,
            ],
            "circle-stroke-color": "#f8fafc",
            "circle-stroke-width": isSelected ? 1.75 : 1,
            "circle-opacity": isSelected ? 1 : 0.4,
          }}
        />
      </Source>
    </>
  );
}

export function MapView() {
  const mapRef = useRef<MapRef>(null);
  const {
    origin,
    destination,
    result,
    isAnalyzing,
    selectedRouteId,
    selectedCheckpointId,
    hoveredRouteId,
    layer,
    showCheckpoints,
    showHeatmap,
    flyToTarget,
    fitBoundsTs,
    selectRoute,
    selectCheckpoint,
    setLayer,
    setShowCheckpoints,
    setShowHeatmap,
    triggerFitBounds,
  } = useTripStore();

  // Fit bounds around all returned routes whenever result or fitBoundsTs updates.
  useEffect(() => {
    if (!result || result.routes.length === 0 || !mapRef.current) return;
    let minLng = Infinity;
    let minLat = Infinity;
    let maxLng = -Infinity;
    let maxLat = -Infinity;

    for (const r of result.routes) {
      for (const seg of r.risk_segments) {
        for (const [lng, lat] of seg.coords) {
          if (lng < minLng) minLng = lng;
          if (lat < minLat) minLat = lat;
          if (lng > maxLng) maxLng = lng;
          if (lat > maxLat) maxLat = lat;
        }
      }
    }
    if (Number.isFinite(minLng)) {
      mapRef.current.fitBounds(
        [
          [minLng, minLat],
          [maxLng, maxLat],
        ],
        { padding: 64, duration: 650 },
      );
    }
  }, [result, fitBoundsTs]);

  // Fly to a specific checkpoint when requested from the side table.
  useEffect(() => {
    if (!flyToTarget || !mapRef.current) return;
    mapRef.current.flyTo({
      center: [flyToTarget.lng, flyToTarget.lat],
      zoom: flyToTarget.zoom ?? 8.5,
      duration: 550,
    });
  }, [flyToTarget]);

  const interactiveLayerIds = useMemo(() => {
    if (!result) return [];
    const ids: string[] = [];
    for (const r of result.routes) {
      ids.push(`checkpoints-circle-${r.id}`, `route-line-${r.id}`);
    }
    return ids;
  }, [result]);

  const orderedRoutes = useMemo(() => {
    if (!result) return [];
    return [...result.routes]
      .map((route, idx) => ({ route, idx }))
      .sort((a, b) => {
        if (a.route.id === selectedRouteId) return 1;
        if (b.route.id === selectedRouteId) return -1;
        return 0;
      });
  }, [result, selectedRouteId]);

  const selectedCheckpoint = useMemo<Checkpoint | null>(() => {
    if (!result || !selectedCheckpointId) return null;
    for (const r of result.routes) {
      const found = r.checkpoints.find((cp) => cp.id === selectedCheckpointId);
      if (found) return found;
    }
    return null;
  }, [result, selectedCheckpointId]);

  const handleMapClick = (e: MapLayerMouseEvent) => {
    const feat = e.features?.[0];
    if (!feat || !result) {
      selectCheckpoint(null);
      return;
    }
    const layerId = feat.layer?.id ?? "";
    const props = feat.properties ?? {};
    const routeId = String(props.routeId || "");
    if (!routeId) return;

    if (routeId !== selectedRouteId) {
      selectRoute(routeId);
    }

    if (layerId.startsWith("checkpoints-circle-")) {
      const cpId = String(props.cpId || "");
      selectCheckpoint(cpId || null);
      return;
    }
    selectCheckpoint(null);
  };

  const handleResetView = () => {
    mapRef.current?.flyTo({
      center: [DEFAULT_VIEW.longitude, DEFAULT_VIEW.latitude],
      zoom: DEFAULT_VIEW.zoom,
      duration: 600,
    });
  };

  return (
    <div className="relative h-full w-full">
      <Map
        ref={mapRef}
        initialViewState={DEFAULT_VIEW}
        style={{ width: "100%", height: "100%" }}
        mapStyle={MAP_STYLE_URL}
        attributionControl={false}
        interactiveLayerIds={interactiveLayerIds}
        onClick={handleMapClick}
        cursor={interactiveLayerIds.length > 0 ? "pointer" : "grab"}
      >
        <NavigationControl position="top-right" />

        <HeatmapLayer
          beforeId={
            orderedRoutes[0]
              ? `route-casing-${orderedRoutes[0].route.id}`
              : undefined
          }
        />

        {orderedRoutes.map(({ route, idx }) => (
          <RouteLayers
            key={route.id}
            route={route}
            routeIndex={idx}
            isSelected={route.id === selectedRouteId}
            isHovered={route.id === hoveredRouteId}
            showCheckpoints={showCheckpoints}
            selectedCheckpointId={selectedCheckpointId}
          />
        ))}

        {result?.routes.map((route) => {
          const midCp =
            route.checkpoints[Math.floor(route.checkpoints.length / 2)];
          if (!midCp) return null;
          const isSelected = route.id === selectedRouteId;
          const isRecommended = route.id === result.recommendation.best_id;
          return (
            <Marker
              key={`label-${route.id}`}
              longitude={midCp.lng}
              latitude={midCp.lat}
              anchor="center"
            >
              <button
                type="button"
                onClick={(ev) => {
                  ev.stopPropagation();
                  selectRoute(route.id);
                }}
                className={`cursor-pointer rounded-full border px-2.5 py-1 text-[11px] font-semibold whitespace-nowrap shadow-md transition-colors ${
                  isSelected
                    ? "border-teal-400 bg-[#0f141c]/95 text-teal-200"
                    : "border-[#263142] bg-[#131922]/90 text-slate-200 hover:border-slate-400"
                }`}
              >
                {isRecommended ? "★ " : ""}
                {route.summary.replace(/^via\s+/i, "")} ·{" "}
                {Math.round(route.distance_mi)} mi ·{" "}
                {formatDuration(route.duration_s)} · Severe{" "}
                {route.metrics.severe_mi} mi
              </button>
            </Marker>
          );
        })}

        {origin && (
          <Marker longitude={origin.lng} latitude={origin.lat} anchor="bottom">
            <div
              className="flex h-7 w-7 items-center justify-center rounded-full border-2 border-white bg-teal-500 text-xs font-bold text-slate-950 shadow-md"
              title={origin.label}
            >
              O
            </div>
          </Marker>
        )}

        {destination && (
          <Marker
            longitude={destination.lng}
            latitude={destination.lat}
            anchor="bottom"
          >
            <div
              className="flex h-7 w-7 items-center justify-center rounded-full border-2 border-white bg-slate-900 text-xs font-bold text-white shadow-md"
              title={destination.label}
            >
              D
            </div>
          </Marker>
        )}

        {selectedCheckpoint && (
          <Popup
            longitude={selectedCheckpoint.lng}
            latitude={selectedCheckpoint.lat}
            anchor="bottom"
            closeOnClick={false}
            onClose={() => selectCheckpoint(null)}
          >
            <CheckpointPopupContent checkpoint={selectedCheckpoint} />
          </Popup>
        )}
      </Map>

      {/* Top-left map controls */}
      <div className="absolute top-3 left-3 z-10 flex flex-wrap items-center gap-1.5">
        {result && (
          <button
            type="button"
            onClick={triggerFitBounds}
            title="Fit routes"
            className="flex items-center gap-1 rounded-md border border-[#263142] bg-[#131922]/95 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:border-teal-400"
          >
            <LocateFixed className="h-3.5 w-3.5 text-teal-400" />
            Fit
          </button>
        )}
        <button
          type="button"
          onClick={handleResetView}
          title="Reset map view"
          className="flex items-center gap-1 rounded-md border border-[#263142] bg-[#131922]/95 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:border-teal-400"
        >
          <RotateCcw className="h-3.5 w-3.5 text-slate-400" />
          Reset
        </button>
        <button
          type="button"
          onClick={() => setShowCheckpoints(!showCheckpoints)}
          aria-pressed={showCheckpoints}
          className={`flex items-center gap-1 rounded-md border px-2.5 py-1.5 text-xs font-medium transition-colors ${
            showCheckpoints
              ? "border-teal-500/70 bg-teal-500/15 text-teal-200"
              : "border-[#263142] bg-[#131922]/95 text-slate-400"
          }`}
        >
          <MapPin className="h-3.5 w-3.5" />
          Checkpoints
        </button>
        <button
          type="button"
          onClick={() => setShowHeatmap(!showHeatmap)}
          aria-pressed={showHeatmap}
          className={`flex items-center gap-1 rounded-md border px-2.5 py-1.5 text-xs font-medium transition-colors ${
            showHeatmap
              ? "border-teal-500/70 bg-teal-500/15 text-teal-200"
              : "border-[#263142] bg-[#131922]/95 text-slate-400"
          }`}
        >
          <Layers className="h-3.5 w-3.5" />
          Weather
        </button>

        {showHeatmap && result && (
          <div
            className="flex overflow-hidden rounded-md border border-[#263142] bg-[#131922]/95"
            role="group"
            aria-label="Weather heatmap layer"
          >
            {LAYER_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setLayer(opt.value)}
                className={`border-r border-[#263142] px-2 py-1.5 text-[11px] font-medium last:border-r-0 ${
                  layer === opt.value
                    ? "bg-teal-500 text-slate-950 font-semibold"
                    : "text-slate-300 hover:bg-[#1b2432]"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {!result && !isAnalyzing && (
        <div className="pointer-events-none absolute top-14 left-1/2 z-5 -translate-x-1/2 rounded-full border border-[#263142] bg-[#131922]/90 px-4 py-1.5 text-xs text-slate-300 shadow-lg">
          Enter trip details to compare up to 3 weather-aware truck routes.
        </div>
      )}

      {isAnalyzing && (
        <div
          className="absolute top-14 left-1/2 z-10 flex -translate-x-1/2 items-center gap-2 rounded-full border border-teal-500/40 bg-[#131922]/95 px-4 py-2 text-xs font-medium text-teal-200 shadow-lg"
          role="status"
          aria-live="polite"
        >
          <span className="h-2.5 w-2.5 animate-ping rounded-full bg-teal-400" />
          Analyzing routes and checkpoint forecasts...
        </div>
      )}

      <TimeSlider />

      {/* Attribution footer */}
      <div className="pointer-events-auto absolute right-2 bottom-1 z-10 rounded bg-[#0c1015]/80 px-2 py-0.5 text-[10px] text-slate-400">
        © OpenStreetMap contributors · OpenFreeMap · openrouteservice / HeiGIT ·
        Open-Meteo
      </div>
    </div>
  );
}

function CheckpointPopupContent({ checkpoint }: { checkpoint: Checkpoint }) {
  const finalMeta = getRiskMeta(checkpoint.level);
  const baseMeta = getRiskMeta(checkpoint.base_level);

  return (
    <div className="min-w-[215px] text-xs text-slate-200">
      <div className="mb-1 flex items-center justify-between gap-2">
        <strong>
          Mile {checkpoint.mile}{" "}
          <span className="font-normal text-slate-400">
            ({checkpoint.miles_to_destination} mi left)
          </span>
        </strong>
        <span
          className="rounded-full px-2 py-0.5 text-[11px] font-bold"
          style={{
            backgroundColor: finalMeta.color,
            color: finalMeta.textColor,
          }}
        >
          {finalMeta.name}
        </span>
      </div>

      <div className="mb-1.5 text-[11px] text-slate-400">
        ETA (Local): {formatLocalTime(checkpoint.eta)}
      </div>

      {checkpoint.weather.available ? (
        <div className="flex flex-col gap-0.5 text-[11px]">
          <div className="text-slate-300">
            {checkpoint.weather.description}
            {checkpoint.weather.temp_f !== null
              ? ` · ${checkpoint.weather.temp_f}°F`
              : ""}
          </div>
          <div>Wind: {checkpoint.weather.wind_mph} mph</div>
          <div>Rain: {checkpoint.weather.rain_in_hr} in/hr</div>
          <div>Snow: {checkpoint.weather.snow_in_hr} in/hr</div>
          {checkpoint.base_level !== checkpoint.level && (
            <div className="mt-1 text-slate-400">
              Weather base: {baseMeta.name} → Load-adjusted: {finalMeta.name}
            </div>
          )}
        </div>
      ) : (
        <div className="rounded bg-slate-800 px-2 py-1 text-[11px] text-slate-300">
          Forecast unavailable for this ETA
        </div>
      )}

      {checkpoint.reasons.length > 0 && (
        <ul className="mt-1.5 list-disc pl-4 text-[11px] text-amber-300">
          {checkpoint.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
