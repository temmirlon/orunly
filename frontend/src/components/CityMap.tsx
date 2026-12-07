"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import type {
  Locale,
  MetricDef,
  RadiusAnalysis,
  RegionFeature,
  SavedListing,
  ThemeMode,
} from "@/lib/types";
import { formatNumber, pickI18n, t } from "@/lib/i18n";
import { getRamp, interpolateColor } from "@/lib/palette";

interface CityMapProps {
  centerLat: number;
  centerLon: number;
  defaultZoom: number;
  regions: RegionFeature[];
  filteredIds: Set<string> | null;
  rentGrid: GeoJSON.FeatureCollection | null;
  showRentGrid: boolean;
  savedListings: SavedListing[];
  radiusMode: boolean;
  radiusResult: RadiusAnalysis | null;
  activeLayer: string;
  activeMetricDef: MetricDef | null;
  selectedRegionId: string | null;
  hoveredRegionId: string | null;
  compareIds: string[];
  theme: ThemeMode;
  locale: Locale;
  onSelectRegion: (regionId: string) => void;
  onHoverRegion: (regionId: string | null) => void;
  onRadiusClick: (lat: number, lon: number) => void;
}

const LIGHT_STYLE = "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json";
const DARK_STYLE = "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json";
const SOURCE_ID = "orunly-districts";
const FILL_LAYER = "orunly-districts-fill";
const LINE_LAYER = "orunly-districts-line";
const ACTIVE_LINE_LAYER = "orunly-districts-active";
const RENT_GRID_SOURCE = "orunly-rent-grid";
const RENT_HEATMAP_LAYER = "orunly-rent-heatmap";
const RADIUS_SOURCE = "orunly-radius";
const RADIUS_FILL_LAYER = "orunly-radius-fill";
const RADIUS_LINE_LAYER = "orunly-radius-line";
const LISTINGS_SOURCE = "orunly-listings";
const LISTINGS_LAYER = "orunly-listings-pins";

function getRegionLayerValue(region: RegionFeature, layerKey: string): number {
  if (layerKey === "__score__") {
    return region.score.total_score;
  }
  return region.metrics[layerKey]?.value ?? 0;
}

function makeCirclePolygon(lat: number, lon: number, radiusM: number): GeoJSON.FeatureCollection {
  const steps = 64;
  const latRad = (lat * Math.PI) / 180;
  const dLat = radiusM / 111_320;
  const dLon = radiusM / (111_320 * Math.cos(latRad));
  const ring: [number, number][] = [];
  for (let i = 0; i <= steps; i++) {
    const theta = (i / steps) * 2 * Math.PI;
    ring.push([lon + dLon * Math.cos(theta), lat + dLat * Math.sin(theta)]);
  }
  return {
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        geometry: { type: "Polygon", coordinates: [ring] },
        properties: {},
      },
    ],
  };
}

export function CityMap({
  centerLat,
  centerLon,
  defaultZoom,
  regions,
  filteredIds,
  rentGrid,
  showRentGrid,
  savedListings,
  radiusMode,
  radiusResult,
  activeLayer,
  activeMetricDef,
  selectedRegionId,
  hoveredRegionId,
  compareIds,
  theme,
  locale,
  onSelectRegion,
  onHoverRegion,
  onRadiusClick,
}: CityMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const [mapReady, setMapReady] = useState(false);
  const [tooltip, setTooltip] = useState<{
    name: string;
    valueText: string;
    x: number;
    y: number;
  } | null>(null);

  const onSelectRef = useRef(onSelectRegion);
  onSelectRef.current = onSelectRegion;
  const onHoverRef = useRef(onHoverRegion);
  onHoverRef.current = onHoverRegion;
  const onRadiusClickRef = useRef(onRadiusClick);
  onRadiusClickRef.current = onRadiusClick;
  const radiusModeRef = useRef(radiusMode);
  radiusModeRef.current = radiusMode;

  const geojson = useMemo<GeoJSON.FeatureCollection>(() => {
    const values = regions.map((r) => getRegionLayerValue(r, activeLayer));
    const min = values.length ? Math.min(...values) : 0;
    const max = values.length ? Math.max(...values) : 100;
    const ramp = getRamp(activeLayer, theme === "dark");

    return {
      type: "FeatureCollection",
      features: regions
        .filter((r) => r.geometry !== null)
        .map((r) => {
          const val = getRegionLayerValue(r, activeLayer);
          const color = interpolateColor(val, min, max, ramp);
          const formatted =
            activeLayer === "__score__"
              ? `${formatNumber(val, locale, 1)} / 100`
              : `${formatNumber(val, locale, activeMetricDef?.decimals ?? 1)} ${activeMetricDef?.unit ?? ""}`.trim();
          const dimmed = filteredIds !== null && !filteredIds.has(r.id) ? 1 : 0;

          return {
            type: "Feature" as const,
            id: r.id,
            geometry: r.geometry as GeoJSON.Geometry,
            properties: {
              id: r.id,
              name: pickI18n(r.name_i18n, locale),
              fillColor: color,
              valueText: formatted,
              isSelected: r.id === selectedRegionId ? 1 : 0,
              isHovered: r.id === hoveredRegionId ? 1 : 0,
              isCompared: compareIds.includes(r.id) ? 1 : 0,
              isDimmed: dimmed,
            },
          };
        }),
    };
  }, [
    regions,
    filteredIds,
    activeLayer,
    activeMetricDef,
    theme,
    locale,
    selectedRegionId,
    hoveredRegionId,
    compareIds,
  ]);

  const listingsGeojson = useMemo<GeoJSON.FeatureCollection>(
    () => ({
      type: "FeatureCollection",
      features: savedListings
        .filter((l) => l.lat !== null && l.lon !== null)
        .map((l) => ({
          type: "Feature" as const,
          geometry: {
            type: "Point" as const,
            coordinates: [l.lon as number, l.lat as number],
          },
          properties: {
            id: l.id,
            title: l.title,
            region_id: l.matched_region_id ?? "",
            price: l.price_per_sqm ?? 0,
            verdict: l.verdict,
          },
        })),
    }),
    [savedListings]
  );

  const radiusGeojson = useMemo<GeoJSON.FeatureCollection>(() => {
    if (!radiusResult) return { type: "FeatureCollection", features: [] };
    return makeCirclePolygon(radiusResult.lat, radiusResult.lon, radiusResult.radius_m);
  }, [radiusResult]);

  const geojsonRef = useRef(geojson);
  geojsonRef.current = geojson;
  const rentGridRef = useRef(rentGrid);
  rentGridRef.current = rentGrid;
  const showRentGridRef = useRef(showRentGrid);
  showRentGridRef.current = showRentGrid;
  const listingsRef = useRef(listingsGeojson);
  listingsRef.current = listingsGeojson;
  const radiusRef = useRef(radiusGeojson);
  radiusRef.current = radiusGeojson;

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: theme === "dark" ? DARK_STYLE : LIGHT_STYLE,
      center: [centerLon, centerLat],
      zoom: defaultZoom,
      attributionControl: { compact: true },
    });

    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "bottom-right");

    const syncLayers = () => {
      if (!map.getSource(SOURCE_ID)) {
        map.addSource(SOURCE_ID, { type: "geojson", data: geojsonRef.current });
      }
      if (!map.getSource(RENT_GRID_SOURCE)) {
        map.addSource(RENT_GRID_SOURCE, {
          type: "geojson",
          data: rentGridRef.current ?? { type: "FeatureCollection", features: [] },
        });
      }
      if (!map.getSource(RADIUS_SOURCE)) {
        map.addSource(RADIUS_SOURCE, { type: "geojson", data: radiusRef.current });
      }
      if (!map.getSource(LISTINGS_SOURCE)) {
        map.addSource(LISTINGS_SOURCE, { type: "geojson", data: listingsRef.current });
      }

      if (!map.getLayer(FILL_LAYER)) {
        map.addLayer({
          id: FILL_LAYER,
          type: "fill",
          source: SOURCE_ID,
          paint: {
            "fill-color": ["get", "fillColor"],
            "fill-opacity": showRentGridRef.current
              ? 0.08
              : [
                  "case",
                  ["==", ["get", "isDimmed"], 1],
                  0.08,
                  ["==", ["get", "isSelected"], 1],
                  0.78,
                  ["==", ["get", "isHovered"], 1],
                  0.68,
                  0.52,
                ],
          },
        });
      }

      if (!map.getLayer(RENT_HEATMAP_LAYER)) {
        map.addLayer({
          id: RENT_HEATMAP_LAYER,
          type: "heatmap",
          source: RENT_GRID_SOURCE,
          layout: {
            visibility: showRentGridRef.current ? "visible" : "none",
          },
          paint: {
            "heatmap-weight": [
              "interpolate",
              ["linear"],
              ["get", "rent"],
              8,
              0.15,
              13,
              0.5,
              18,
              0.85,
              24,
              1.0,
            ],
            "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 10, 0.85, 14, 1.8],
            "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 10, 12, 13, 24, 15, 36],
            "heatmap-opacity": 0.78,
            "heatmap-color": [
              "interpolate",
              ["linear"],
              ["heatmap-density"],
              0,
              "rgba(47, 93, 80, 0)",
              0.2,
              "#CFE0D5",
              0.45,
              "#DFDFC9",
              0.65,
              "#E3C6A8",
              0.85,
              "#D49A7A",
              1.0,
              "#AE644E",
            ],
          },
        });
      }

      if (!map.getLayer(LINE_LAYER)) {
        map.addLayer({
          id: LINE_LAYER,
          type: "line",
          source: SOURCE_ID,
          paint: {
            "line-color": theme === "dark" ? "rgba(255,255,255,0.22)" : "rgba(28,29,31,0.2)",
            "line-width": 1,
          },
        });
      }

      if (!map.getLayer(ACTIVE_LINE_LAYER)) {
        map.addLayer({
          id: ACTIVE_LINE_LAYER,
          type: "line",
          source: SOURCE_ID,
          paint: {
            "line-color": theme === "dark" ? "#F1F0EC" : "#1C1D1F",
            "line-width": [
              "case",
              ["==", ["get", "isSelected"], 1],
              2.5,
              ["==", ["get", "isHovered"], 1],
              1.8,
              ["==", ["get", "isCompared"], 1],
              2.0,
              0,
            ],
          },
        });
      }

      if (!map.getLayer(RADIUS_FILL_LAYER)) {
        map.addLayer({
          id: RADIUS_FILL_LAYER,
          type: "fill",
          source: RADIUS_SOURCE,
          paint: {
            "fill-color": "#2F5D50",
            "fill-opacity": 0.16,
          },
        });
      }

      if (!map.getLayer(RADIUS_LINE_LAYER)) {
        map.addLayer({
          id: RADIUS_LINE_LAYER,
          type: "line",
          source: RADIUS_SOURCE,
          paint: {
            "line-color": "#2F5D50",
            "line-width": 2,
            "line-dasharray": [3, 2],
          },
        });
      }

      if (!map.getLayer(LISTINGS_LAYER)) {
        map.addLayer({
          id: LISTINGS_LAYER,
          type: "circle",
          source: LISTINGS_SOURCE,
          paint: {
            "circle-radius": 6.5,
            "circle-color": [
              "match",
              ["get", "verdict"],
              "below_market",
              "#2F5D50",
              "above_market",
              "#B5725C",
              "#526470",
            ],
            "circle-stroke-width": 2,
            "circle-stroke-color": "#FFFFFF",
          },
        });
      }

      setMapReady(true);
    };

    map.on("style.load", syncLayers);

    map.on("mousemove", FILL_LAYER, (e) => {
      map.getCanvas().style.cursor = radiusModeRef.current ? "crosshair" : "pointer";
      const feat = e.features?.[0];
      if (!feat?.properties) return;
      const id = String(feat.properties.id ?? "");
      onHoverRef.current(id || null);
      setTooltip({
        name: String(feat.properties.name ?? ""),
        valueText: String(feat.properties.valueText ?? ""),
        x: e.point.x,
        y: e.point.y,
      });
    });

    map.on("mouseleave", FILL_LAYER, () => {
      map.getCanvas().style.cursor = "";
      onHoverRef.current(null);
      setTooltip(null);
    });

    map.on("click", (e) => {
      if (radiusModeRef.current) {
        onRadiusClickRef.current(e.lngLat.lat, e.lngLat.lng);
        return;
      }
      const feats = map.queryRenderedFeatures(e.point, { layers: [FILL_LAYER] });
      const id = feats[0]?.properties?.id;
      if (typeof id === "string") {
        onSelectRef.current(id);
      }
    });

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [centerLat, centerLon, defaultZoom]);

  const prevThemeRef = useRef<ThemeMode>(theme);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || prevThemeRef.current === theme) return;
    prevThemeRef.current = theme;
    setMapReady(false);
    map.setStyle(theme === "dark" ? DARK_STYLE : LIGHT_STYLE);
  }, [theme]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const src = map.getSource(SOURCE_ID) as maplibregl.GeoJSONSource | undefined;
    if (src) src.setData(geojson);
  }, [geojson, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const src = map.getSource(LISTINGS_SOURCE) as maplibregl.GeoJSONSource | undefined;
    if (src) src.setData(listingsGeojson);
  }, [listingsGeojson, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const src = map.getSource(RADIUS_SOURCE) as maplibregl.GeoJSONSource | undefined;
    if (src) src.setData(radiusGeojson);
  }, [radiusGeojson, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const gridSrc = map.getSource(RENT_GRID_SOURCE) as maplibregl.GeoJSONSource | undefined;
    if (gridSrc && rentGrid) {
      gridSrc.setData(rentGrid);
    }
    if (map.getLayer(RENT_HEATMAP_LAYER)) {
      map.setLayoutProperty(
        RENT_HEATMAP_LAYER,
        "visibility",
        showRentGrid ? "visible" : "none"
      );
    }
    if (map.getLayer(FILL_LAYER)) {
      map.setPaintProperty(
        FILL_LAYER,
        "fill-opacity",
        showRentGrid
          ? 0.08
          : [
              "case",
              ["==", ["get", "isDimmed"], 1],
              0.08,
              ["==", ["get", "isSelected"], 1],
              0.78,
              ["==", ["get", "isHovered"], 1],
              0.68,
              0.52,
            ]
      );
    }
  }, [rentGrid, showRentGrid, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedRegionId) return;
    const target = regions.find((r) => r.id === selectedRegionId);
    if (!target) return;
    map.flyTo({
      center: [target.center_lon, target.center_lat],
      zoom: Math.max(map.getZoom(), 12.1),
      duration: 600,
      essential: true,
    });
  }, [selectedRegionId, regions]);

  return (
    <div className="relative h-full w-full">
      <div ref={containerRef} className="h-full w-full" />
      {tooltip && !radiusMode && (
        <div
          className="glass-panel pointer-events-none absolute z-20 rounded-xl px-3 py-2 text-xs transition-opacity"
          style={{
            left: Math.min(tooltip.x + 14, 520),
            top: Math.max(14, tooltip.y - 52),
          }}
        >
          <div className="font-semibold text-[var(--ink)]">{tooltip.name}</div>
          <div className="mt-0.5 text-[var(--ink-muted)]">
            {activeLayer === "__score__"
              ? t(locale, "overallScore")
              : activeMetricDef
                ? pickI18n(activeMetricDef.label_i18n, locale)
                : ""}
            :{" "}
            <span className="font-medium text-[var(--ink)]">{tooltip.valueText}</span>
          </div>
        </div>
      )}
    </div>
  );
}
