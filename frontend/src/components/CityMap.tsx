"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import type { Locale, MetricDef, RegionFeature, ThemeMode } from "@/lib/types";
import { formatNumber, pickI18n, t } from "@/lib/i18n";
import { getRamp, interpolateColor } from "@/lib/palette";

interface CityMapProps {
  centerLat: number;
  centerLon: number;
  defaultZoom: number;
  regions: RegionFeature[];
  rentGrid: GeoJSON.FeatureCollection | null;
  showRentGrid: boolean;
  activeLayer: string;
  activeMetricDef: MetricDef | null;
  selectedRegionId: string | null;
  hoveredRegionId: string | null;
  compareIds: string[];
  theme: ThemeMode;
  locale: Locale;
  onSelectRegion: (regionId: string) => void;
  onHoverRegion: (regionId: string | null) => void;
}

const LIGHT_STYLE = "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json";
const DARK_STYLE = "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json";
const SOURCE_ID = "orunly-districts";
const FILL_LAYER = "orunly-districts-fill";
const LINE_LAYER = "orunly-districts-line";
const ACTIVE_LINE_LAYER = "orunly-districts-active";
const RENT_GRID_SOURCE = "orunly-rent-grid";
const RENT_HEATMAP_LAYER = "orunly-rent-heatmap";

function getRegionLayerValue(region: RegionFeature, layerKey: string): number {
  if (layerKey === "__score__") {
    return region.score.total_score;
  }
  return region.metrics[layerKey]?.value ?? 0;
}

export function CityMap({
  centerLat,
  centerLon,
  defaultZoom,
  regions,
  rentGrid,
  showRentGrid,
  activeLayer,
  activeMetricDef,
  selectedRegionId,
  hoveredRegionId,
  compareIds,
  theme,
  locale,
  onSelectRegion,
  onHoverRegion,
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
            },
          };
        }),
    };
  }, [
    regions,
    activeLayer,
    activeMetricDef,
    theme,
    locale,
    selectedRegionId,
    hoveredRegionId,
    compareIds,
  ]);

  const geojsonRef = useRef(geojson);
  geojsonRef.current = geojson;
  const rentGridRef = useRef(rentGrid);
  rentGridRef.current = rentGrid;
  const showRentGridRef = useRef(showRentGrid);
  showRentGridRef.current = showRentGrid;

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

      setMapReady(true);
    };

    map.on("style.load", syncLayers);

    map.on("mousemove", FILL_LAYER, (e) => {
      map.getCanvas().style.cursor = "pointer";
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

    map.on("click", FILL_LAYER, (e) => {
      const feat = e.features?.[0];
      const id = feat?.properties?.id;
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
      {tooltip && (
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
