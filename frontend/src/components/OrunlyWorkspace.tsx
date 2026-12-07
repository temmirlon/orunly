"use client";

import { useEffect, useMemo, useState } from "react";
import {
  FileSearch,
  Info,
  Layers,
  Moon,
  Scale,
  Search,
  SlidersHorizontal,
  Sparkles,
  Sun,
  X,
} from "lucide-react";
import { fetchCities, fetchRegions, searchAddress } from "@/lib/api";
import { formatNumber, pickI18n, t } from "@/lib/i18n";
import { getRamp } from "@/lib/palette";
import type { CityPack, GeocodeHit, Locale, RegionFeature, ThemeMode } from "@/lib/types";
import { AdvisorDrawer } from "./AdvisorDrawer";
import { CityMap } from "./CityMap";
import { CompareModal } from "./CompareModal";
import { DistrictPanel } from "./DistrictPanel";
import { ListingModal } from "./ListingModal";

export function OrunlyWorkspace() {
  const [locale, setLocale] = useState<Locale>("en");
  const [theme, setTheme] = useState<ThemeMode>("light");
  const [city, setCity] = useState<CityPack | null>(null);
  const [regions, setRegions] = useState<RegionFeature[]>([]);
  const [profileId, setProfileId] = useState<string>("balanced");
  const [activeLayer, setActiveLayer] = useState<string>("rent_net_cold_eur_sqm");
  const [selectedRegionId, setSelectedRegionId] = useState<string | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [showCompare, setShowCompare] = useState(false);
  const [showSources, setShowSources] = useState(false);
  const [showAdvisor, setShowAdvisor] = useState(false);
  const [showListing, setShowListing] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [addressHits, setAddressHits] = useState<GeocodeHit[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Sync dark class on <html>
  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  // Load city pack
  useEffect(() => {
    let active = true;
    fetchCities()
      .then((packs) => {
        if (!active || !packs.length) return;
        setCity(packs[0]);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load");
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  // Load regions when city or profile changes
  useEffect(() => {
    if (!city) return;
    let active = true;
    fetchRegions(city.city_id, profileId)
      .then((res) => {
        if (!active) return;
        setRegions(res.regions);
        setLoading(false);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load regions");
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [city, profileId]);

  const activeMetricDef = useMemo(() => {
    if (!city || activeLayer === "__score__") return null;
    return city.metrics.find((m) => m.key === activeLayer) ?? null;
  }, [city, activeLayer]);

  const selectedRegion = useMemo(
    () => regions.find((r) => r.id === selectedRegionId) ?? null,
    [regions, selectedRegionId]
  );

  const comparedRegions = useMemo(
    () => regions.filter((r) => compareIds.includes(r.id)),
    [regions, compareIds]
  );

  const filteredRegions = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return [];
    return regions
      .filter((r) => pickI18n(r.name_i18n, locale).toLowerCase().includes(q))
      .slice(0, 7);
  }, [regions, searchQuery, locale]);

  // Debounced Nominatim address geocoding for street/landmark queries
  useEffect(() => {
    const q = searchQuery.trim();
    if (!city || q.length < 4) {
      setAddressHits([]);
      return;
    }
    const timer = window.setTimeout(() => {
      searchAddress(q, city.city_id)
        .then((hits) => setAddressHits(hits.slice(0, 4)))
        .catch(() => setAddressHits([]));
    }, 350);
    return () => window.clearTimeout(timer);
  }, [searchQuery, city]);

  const legendStats = useMemo(() => {
    if (!regions.length) return { min: 0, max: 100 };
    const vals = regions.map((r) =>
      activeLayer === "__score__"
        ? r.score.total_score
        : (r.metrics[activeLayer]?.value ?? 0)
    );
    return { min: Math.min(...vals), max: Math.max(...vals) };
  }, [regions, activeLayer]);

  const toggleCompare = (regionId: string) => {
    setCompareIds((prev) => {
      if (prev.includes(regionId)) return prev.filter((id) => id !== regionId);
      if (prev.length >= 4) return prev;
      return [...prev, regionId];
    });
  };

  const ramp = getRamp(activeLayer, theme === "dark");

  if (loading && !city) {
    return (
      <main className="flex h-screen w-screen items-center justify-center bg-[var(--bg-canvas)] text-sm text-[var(--ink-muted)]">
        {t(locale, "loading")}
      </main>
    );
  }

  if (error || !city) {
    return (
      <main className="flex h-screen w-screen flex-col items-center justify-center gap-2 bg-[var(--bg-canvas)] p-6 text-center">
        <h1 className="text-lg font-semibold text-[var(--ink)]">{t(locale, "errorTitle")}</h1>
        <p className="text-sm text-[var(--ink-muted)]">{t(locale, "errorSubtitle")}</p>
      </main>
    );
  }

  return (
    <main className="relative h-screen w-screen overflow-hidden bg-[var(--bg-canvas)]">
      {/* Full-viewport interactive MapLibre map */}
      <CityMap
        centerLat={city.center_lat}
        centerLon={city.center_lon}
        defaultZoom={city.default_zoom}
        regions={regions}
        activeLayer={activeLayer}
        activeMetricDef={activeMetricDef}
        selectedRegionId={selectedRegionId}
        compareIds={compareIds}
        theme={theme}
        locale={locale}
        onSelectRegion={(id) => {
          setSelectedRegionId(id);
          setSearchOpen(false);
        }}
      />

      {/* Top-left floating bar: Brand + Search + Controls */}
      <div className="fixed left-4 top-4 z-20 flex flex-wrap items-center gap-2">
        <div className="glass-panel flex items-center gap-3 rounded-2xl px-4 py-2.5">
          <span className="text-sm font-semibold tracking-tight text-[var(--ink)]">orunly</span>
          <span className="h-3.5 w-px bg-[var(--border-strong)]" />
          <span className="text-xs font-medium text-[var(--ink-muted)]">
            {pickI18n(city.name_i18n, locale)}
          </span>
        </div>

        {/* District Search */}
        <div className="relative">
          <div className="glass-panel flex items-center gap-2 rounded-2xl px-3.5 py-2">
            <Search className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
            <input
              type="text"
              value={searchQuery}
              onFocus={() => setSearchOpen(true)}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setSearchOpen(true);
              }}
              placeholder={t(locale, "searchPlaceholder")}
              className="w-48 bg-transparent text-xs text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:outline-none sm:w-56"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                className="text-[var(--ink-muted)] hover:text-[var(--ink)]"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {searchOpen && (filteredRegions.length > 0 || addressHits.length > 0) && (
            <div className="glass-panel absolute left-0 right-0 top-11 z-30 overflow-hidden rounded-xl py-1">
              {filteredRegions.length > 0 && (
                <>
                  <div className="px-3.5 pt-1.5 pb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                    {t(locale, "districtsLabel")}
                  </div>
                  {filteredRegions.map((r) => (
                    <button
                      key={r.id}
                      type="button"
                      onClick={() => {
                        setSelectedRegionId(r.id);
                        setShowAdvisor(false);
                        setSearchQuery(pickI18n(r.name_i18n, locale));
                        setSearchOpen(false);
                      }}
                      className="flex w-full items-center justify-between px-3.5 py-2 text-left text-xs text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
                    >
                      <span className="truncate">{pickI18n(r.name_i18n, locale)}</span>
                      <span className="ml-2 shrink-0 text-[11px] font-medium text-[var(--accent)]">
                        {formatNumber(r.score.total_score, locale, 0)}
                      </span>
                    </button>
                  ))}
                </>
              )}
              {addressHits.length > 0 && (
                <>
                  <div className="px-3.5 pt-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                    {t(locale, "addressesLabel")}
                  </div>
                  {addressHits.map((h, i) => (
                    <button
                      key={`${h.lat}-${h.lon}-${i}`}
                      type="button"
                      onClick={() => {
                        if (h.region_id) {
                          setSelectedRegionId(h.region_id);
                          setShowAdvisor(false);
                        }
                        setSearchQuery(h.display_name.split(",")[0] ?? h.display_name);
                        setSearchOpen(false);
                      }}
                      className="flex w-full flex-col px-3.5 py-2 text-left text-xs text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
                    >
                      <span className="truncate">{h.display_name}</span>
                      {h.region_name && (
                        <span className="text-[10px] text-[var(--accent)]">{h.region_name}</span>
                      )}
                    </button>
                  ))}
                </>
              )}
            </div>
          )}
        </div>

        {/* AI Advisor, Listing Check, Theme & Locale & Sources */}
        <div className="glass-panel flex items-center gap-1 rounded-2xl p-1">
          <button
            type="button"
            onClick={() => {
              setShowAdvisor((v) => !v);
              if (!showAdvisor) setSelectedRegionId(null);
            }}
            className={`inline-flex items-center gap-1.5 rounded-xl px-2.5 py-1.5 text-[11px] font-medium transition ${
              showAdvisor
                ? "bg-[var(--accent)] text-white"
                : "text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
            }`}
          >
            <Sparkles className="h-3.5 w-3.5" />
            {t(locale, "advisorTitle")}
          </button>
          <button
            type="button"
            onClick={() => setShowListing(true)}
            className="inline-flex items-center gap-1.5 rounded-xl px-2.5 py-1.5 text-[11px] font-medium text-[var(--ink)] transition hover:bg-[var(--surface-subtle)]"
          >
            <FileSearch className="h-3.5 w-3.5" />
            {t(locale, "listingTitle")}
          </button>
          <span className="mx-0.5 h-3.5 w-px bg-[var(--border)]" />
          <button
            type="button"
            onClick={() => setLocale(locale === "en" ? "de" : "en")}
            className="rounded-xl px-2.5 py-1.5 text-[11px] font-semibold uppercase tracking-wide text-[var(--ink)] transition hover:bg-[var(--surface-subtle)]"
          >
            {locale === "en" ? "DE" : "EN"}
          </button>
          <button
            type="button"
            onClick={() => setTheme(theme === "light" ? "dark" : "light")}
            aria-label="Toggle theme"
            className="rounded-xl p-1.5 text-[var(--ink)] transition hover:bg-[var(--surface-subtle)]"
          >
            {theme === "light" ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
          </button>
          <button
            type="button"
            onClick={() => setShowSources(true)}
            aria-label={t(locale, "sourcesTitle")}
            className="rounded-xl p-1.5 text-[var(--ink-muted)] transition hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
          >
            <Info className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Bottom-left floating Layer & Priority Profile dock */}
      <div className="glass-panel fixed bottom-4 left-4 z-20 w-[330px] max-w-[calc(100vw-2rem)] space-y-3.5 rounded-2xl p-4">
        {/* Heatmap Layer Selector */}
        <div>
          <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
            <Layers className="h-3.5 w-3.5" />
            {t(locale, "heatmapLayer")}
          </div>
          <div className="flex flex-wrap gap-1.5">
            <button
              type="button"
              onClick={() => setActiveLayer("__score__")}
              className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                activeLayer === "__score__"
                  ? "bg-[var(--accent)] text-white"
                  : "bg-[var(--surface-subtle)] text-[var(--ink)] hover:opacity-80"
              }`}
            >
              {t(locale, "overallScore")}
            </button>
            {city.metrics.map((m) => (
              <button
                key={m.key}
                type="button"
                onClick={() => setActiveLayer(m.key)}
                className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                  activeLayer === m.key
                    ? "bg-[var(--accent)] text-white"
                    : "bg-[var(--surface-subtle)] text-[var(--ink)] hover:opacity-80"
                }`}
              >
                {pickI18n(m.label_i18n, locale)}
              </button>
            ))}
          </div>

          {/* Calm Color Legend */}
          <div className="mt-3">
            <div className="flex h-2 w-full overflow-hidden rounded-full">
              {ramp.map((hex) => (
                <div key={hex} className="flex-1" style={{ backgroundColor: hex }} />
              ))}
            </div>
            <div className="mt-1 flex justify-between text-[10px] tabular-nums text-[var(--ink-muted)]">
              <span>
                {formatNumber(
                  legendStats.min,
                  locale,
                  activeLayer === "__score__" ? 0 : (activeMetricDef?.decimals ?? 1)
                )}{" "}
                {activeLayer === "__score__" ? "/ 100" : (activeMetricDef?.unit ?? "")}
              </span>
              <span>
                {formatNumber(
                  legendStats.max,
                  locale,
                  activeLayer === "__score__" ? 0 : (activeMetricDef?.decimals ?? 1)
                )}{" "}
                {activeLayer === "__score__" ? "/ 100" : (activeMetricDef?.unit ?? "")}
              </span>
            </div>
          </div>
        </div>

        {/* Priority Profiles */}
        <div className="border-t border-[var(--border)] pt-3">
          <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
            <SlidersHorizontal className="h-3.5 w-3.5" />
            {t(locale, "priorityProfile")}
          </div>
          <div className="grid grid-cols-2 gap-1.5">
            {city.profiles.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => setProfileId(p.id)}
                className={`rounded-lg border px-2.5 py-1.5 text-left text-[11px] font-medium transition ${
                  profileId === p.id
                    ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent)]"
                    : "border-[var(--border)] bg-[var(--surface-solid)] text-[var(--ink)] hover:border-[var(--border-strong)]"
                }`}
              >
                {pickI18n(p.name_i18n, locale)}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Subtle center-bottom hint or Compare pill */}
      {compareIds.length >= 2 ? (
        <div className="fixed bottom-4 left-1/2 z-20 -translate-x-1/2">
          <button
            type="button"
            onClick={() => setShowCompare(true)}
            className="flex items-center gap-2 rounded-full bg-[var(--accent)] px-5 py-2.5 text-xs font-semibold text-white shadow-lg transition hover:opacity-95"
          >
            <Scale className="h-3.5 w-3.5" />
            {t(locale, "compareOpen")} ({compareIds.length})
          </button>
        </div>
      ) : (
        !selectedRegion && (
          <div className="glass-panel pointer-events-none fixed bottom-4 left-1/2 z-10 hidden -translate-x-1/2 rounded-full px-4 py-2 text-xs text-[var(--ink-muted)] lg:block">
            {t(locale, "clickHint")}
          </div>
        )
      )}

      {/* Right District Dashboard Panel */}
      {selectedRegion && !showAdvisor && (
        <DistrictPanel
          region={selectedRegion}
          metrics={city.metrics}
          sources={city.sources}
          locale={locale}
          isCompared={compareIds.includes(selectedRegion.id)}
          onToggleCompare={toggleCompare}
          onClose={() => setSelectedRegionId(null)}
        />
      )}

      {/* Grounded AI Advisor Drawer */}
      {showAdvisor && (
        <AdvisorDrawer
          cityId={city.city_id}
          profileId={profileId}
          locale={locale}
          onClose={() => setShowAdvisor(false)}
        />
      )}

      {/* Listing Analyzer Modal (F-15) */}
      {showListing && (
        <ListingModal
          cityId={city.city_id}
          profileId={profileId}
          locale={locale}
          onSelectRegion={(id) => {
            setSelectedRegionId(id);
            setShowAdvisor(false);
          }}
          onClose={() => setShowListing(false)}
        />
      )}

      {/* Comparison Modal */}
      {showCompare && comparedRegions.length >= 2 && (
        <CompareModal
          regions={comparedRegions}
          metrics={city.metrics}
          locale={locale}
          onRemove={(id) => {
            const next = compareIds.filter((x) => x !== id);
            setCompareIds(next);
            if (next.length < 2) setShowCompare(false);
          }}
          onClose={() => setShowCompare(false)}
        />
      )}

      {/* Sources & Licenses Modal */}
      {showSources && (
        <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/35 p-4 backdrop-blur-sm">
          <div className="glass-panel w-full max-w-lg rounded-2xl p-6">
            <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
              <h2 className="text-sm font-semibold text-[var(--ink)]">
                {t(locale, "sourcesTitle")}
              </h2>
              <button
                type="button"
                onClick={() => setShowSources(false)}
                className="rounded-lg p-1 text-[var(--ink-muted)] hover:text-[var(--ink)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-4 space-y-3">
              {city.sources.map((s) => (
                <div
                  key={s.id}
                  className="rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <a
                      href={s.url}
                      target="_blank"
                      rel="noreferrer"
                      className="font-semibold text-[var(--ink)] underline-offset-2 hover:underline"
                    >
                      {s.name}
                    </a>
                    <span className="rounded bg-[var(--surface-subtle)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--ink-muted)]">
                      {s.license}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-[var(--ink-muted)]">{s.attribution}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
