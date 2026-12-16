import { useEffect, useMemo, useRef, useState } from "react";
import Map, {
  Layer,
  Marker,
  NavigationControl,
  Popup,
  Source,
  type MapLayerMouseEvent,
  type MapRef,
} from "react-map-gl";
import type { Checkpoint, RouteOption } from "../api/types";
import { formatDuration, formatLocalTime } from "../lib/format";
import { getRiskMeta, RISK_COLORS } from "../lib/risk";
import { useTripStore } from "../state/tripStore";
import { HeatmapLayer } from "./HeatmapLayer";
import { TimeSlider } from "./TimeSlider";

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN || "";
const HAS_VALID_TOKEN =
  Boolean(MAPBOX_TOKEN) && MAPBOX_TOKEN !== "your-public-mapbox-token";

const RISK_COLOR_EXPRESSION = [
  "match",
  ["get", "level"],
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
] as unknown as mapboxgl.ExpressionSpecification;

interface SelectedCheckpoint {
  routeId: string;
  checkpoint: Checkpoint;
}

function RouteLayers({
  route,
  isSelected,
  isHovered,
}: {
  route: RouteOption;
  isSelected: boolean;
  isHovered: boolean;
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
          routeId: route.id,
          level: cp.level,
          mile: cp.mile,
        },
      })),
    }),
    [route.id, route.checkpoints],
  );

  const lineWidth = isSelected ? 6 : isHovered ? 5 : 3.5;
  const lineOpacity = isSelected ? 0.95 : isHovered ? 0.85 : 0.45;

  return (
    <>
      <Source id={`route-src-${route.id}`} type="geojson" data={lineGeoJson}>
        <Layer
          id={`route-casing-${route.id}`}
          type="line"
          layout={{ "line-cap": "round", "line-join": "round" }}
          paint={{
            "line-color": "#ffffff",
            "line-width": lineWidth + 3,
            "line-opacity": isSelected ? 0.9 : 0.55,
          }}
        />
        <Layer
          id={`route-line-${route.id}`}
          type="line"
          layout={{ "line-cap": "round", "line-join": "round" }}
          paint={{
            "line-color": RISK_COLOR_EXPRESSION,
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
          paint={{
            "circle-color": RISK_COLOR_EXPRESSION,
            "circle-radius": isSelected ? 6 : 4,
            "circle-stroke-color": "#ffffff",
            "circle-stroke-width": isSelected ? 1.75 : 1,
            "circle-opacity": isSelected ? 1 : 0.45,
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
    hoveredRouteId,
    flyToTarget,
    selectRoute,
  } = useTripStore();

  const [popupCp, setPopupCp] = useState<SelectedCheckpoint | null>(null);

  // Clear popup when a new analysis result arrives.
  useEffect(() => {
    setPopupCp(null);
  }, [result]);

  // Fit bounds around all returned routes whenever result updates.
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
        { padding: 64, duration: 700 },
      );
    }
  }, [result]);

  // Fly to a specific checkpoint when requested from the side table.
  useEffect(() => {
    if (!flyToTarget || !mapRef.current) return;
    mapRef.current.flyTo({
      center: [flyToTarget.lng, flyToTarget.lat],
      zoom: flyToTarget.zoom ?? 9,
      duration: 600,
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
    // Render unselected routes first so selected route draws on top.
    return [...result.routes].sort((a, b) => {
      if (a.id === selectedRouteId) return 1;
      if (b.id === selectedRouteId) return -1;
      return 0;
    });
  }, [result, selectedRouteId]);

  const handleMapClick = (e: MapLayerMouseEvent) => {
    const feat = e.features?.[0];
    if (!feat || !result) {
      setPopupCp(null);
      return;
    }
    const layerId = feat.layer?.id ?? "";
    const props = feat.properties ?? {};
    const routeId = String(props.routeId || "");
    if (!routeId) return;

    selectRoute(routeId);

    if (layerId.startsWith("checkpoints-circle-")) {
      const idx = Number(props.idx);
      const route = result.routes.find((r) => r.id === routeId);
      const cp = route?.checkpoints[idx];
      if (cp) {
        setPopupCp({ routeId, checkpoint: cp });
        return;
      }
    }
    setPopupCp(null);
  };

  if (!HAS_VALID_TOKEN) {
    return (
      <div className="empty-map-state">
        <h2>Mapbox token required for map tiles</h2>
        <p>
          Add <code>VITE_MAPBOX_TOKEN=your_public_token</code> to{" "}
          <code>frontend/.env</code> and restart the dev server.
        </p>
      </div>
    );
  }

  return (
    <div className="map-wrapper">
      <Map
        ref={mapRef}
        mapboxAccessToken={MAPBOX_TOKEN}
        initialViewState={{
          longitude: -86.5,
          latitude: 38.5,
          zoom: 4,
        }}
        style={{ width: "100%", height: "100%" }}
        mapStyle="mapbox://styles/mapbox/light-v11"
        interactiveLayerIds={interactiveLayerIds}
        onClick={handleMapClick}
        cursor={interactiveLayerIds.length > 0 ? "pointer" : "grab"}
      >
        <NavigationControl position="top-right" />

        <HeatmapLayer
          beforeId={
            orderedRoutes[0] ? `route-casing-${orderedRoutes[0].id}` : undefined
          }
        />

        {orderedRoutes.map((route) => (
          <RouteLayers
            key={route.id}
            route={route}
            isSelected={route.id === selectedRouteId}
            isHovered={route.id === hoveredRouteId}
          />
        ))}

        {result?.routes.map((route) => {
          const midCp =
            route.checkpoints[Math.floor(route.checkpoints.length / 2)];
          if (!midCp) return null;
          const isSelected = route.id === selectedRouteId;
          return (
            <Marker
              key={`label-${route.id}`}
              longitude={midCp.lng}
              latitude={midCp.lat}
              anchor="center"
            >
              <button
                type="button"
                className={`route-map-pill ${isSelected ? "selected" : ""}`}
                onClick={(ev) => {
                  ev.stopPropagation();
                  selectRoute(route.id);
                }}
              >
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
            <div className="pin pin-origin" title={origin.label}>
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
            <div className="pin pin-dest" title={destination.label}>
              D
            </div>
          </Marker>
        )}

        {popupCp && (
          <Popup
            longitude={popupCp.checkpoint.lng}
            latitude={popupCp.checkpoint.lat}
            anchor="bottom"
            closeOnClick={false}
            onClose={() => setPopupCp(null)}
          >
            <CheckpointPopupContent checkpoint={popupCp.checkpoint} />
          </Popup>
        )}
      </Map>

      {!result && !isAnalyzing && (
        <div className="map-empty-overlay">
          Enter origin, destination, departure, and load weight to compare 3
          weather-aware routes.
        </div>
      )}

      {isAnalyzing && (
        <div className="map-loading-overlay" role="status" aria-live="polite">
          <span className="loading-dot" />
          Analyzing routes and weather checkpoints...
        </div>
      )}

      <TimeSlider />
    </div>
  );
}

function CheckpointPopupContent({ checkpoint }: { checkpoint: Checkpoint }) {
  const meta = getRiskMeta(checkpoint.level);
  return (
    <div className="cp-popup">
      <div className="cp-popup-header">
        <strong>Mile {checkpoint.mile}</strong>
        <span
          className="risk-pill"
          style={{ backgroundColor: meta.color, color: meta.textColor }}
        >
          {meta.name}
        </span>
      </div>
      <div className="cp-popup-eta">
        ETA (Local): {formatLocalTime(checkpoint.eta)}
      </div>
      <div className="cp-popup-grid">
        <span>Wind: {checkpoint.wind_mph} mph</span>
        <span>Rain: {checkpoint.rain_in_hr} in/hr</span>
        <span>Snow: {checkpoint.snow_in_hr} in/hr</span>
      </div>
      {checkpoint.reasons.length > 0 && (
        <ul className="cp-popup-reasons">
          {checkpoint.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
