"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  CircleDot,
  Compass,
  FileSearch,
  Filter,
  Grid2x2,
  Info,
  Moon,
  Scale,
  Search,
  SlidersHorizontal,
  Sparkles,
  Sun,
  X,
} from "lucide-react";
import {
  fetchCities,
  fetchRadiusAnalysis,
  fetchRegions,
  fetchRentGrid,
  fetchSavedListings,
  filterRegions,
  scoreWithCustomWeights,
  searchAddress,
} from "@/lib/api";
import { formatNumber, pickI18n, t } from "@/lib/i18n";
import { getRamp } from "@/lib/palette";
import type {
  CityPack,
  GeocodeHit,
  Locale,
  RadiusAnalysis,
  RegionFeature,
  SavedListing,
  ThemeMode,
} from "@/lib/types";
import { AdvisorDrawer } from "./AdvisorDrawer";
import { CityMap } from "./CityMap";
import { CompareModal } from "./CompareModal";
import { DistrictPanel } from "./DistrictPanel";
import { ListingModal } from "./ListingModal";

type LeftTab = "explore" | "advisor" | "listing";

export function OrunlyWorkspace() {
  const [locale, setLocale] = useState<Locale>("en");
  const [theme, setTheme] = useState<ThemeMode>("light");
  const [activeTab, setActiveTab] = useState<LeftTab>("explore");

  const [city, setCity] = useState<CityPack | null>(null);
  const [regions, setRegions] = useState<RegionFeature[]>([]);
  const [filteredIds, setFilteredIds] = useState<Set<string> | null>(null);
  const [rentGrid, setRentGrid] = useState<GeoJSON.FeatureCollection | null>(null);
  const [showRentGrid, setShowRentGrid] = useState(false);

  const [savedListings, setSavedListings] = useState<SavedListing[]>([]);
  const [districtAsking, setDistrictAsking] = useState<
    Record<string, { avg_asking_eur_sqm: number; count: number }>
  >({});

  const [radiusMode, setRadiusMode] = useState(false);
  const [radiusResult, setRadiusResult] = useState<RadiusAnalysis | null>(null);

  const [profileId, setProfileId] = useState<string>("balanced");
  const [weightsOpen, setWeightsOpen] = useState(false);
  const [customWeights, setCustomWeights] = useState<Record<string, number> | null>(null);

  const [filtersOpen, setFiltersOpen] = useState(false);
  const [maxRent, setMaxRent] = useState<string>("");
  const [minGreen, setMinGreen] = useState<string>("");
  const [anchorId, setAnchorId] = useState<string>("tum");
  const [maxTravel, setMaxTravel] = useState<string>("");

  const [activeLayer, setActiveLayer] = useState<string>("rent_net_cold_eur_sqm");
  const [selectedRegionId, setSelectedRegionId] = useState<string | null>(null);
  const [hoveredRegionId, setHoveredRegionId] = useState<string | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [showCompare, setShowCompare] = useState(false);
  const [showSources, setShowSources] = useState(false);

  const [searchQuery, setSearchQuery] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [addressHits, setAddressHits] = useState<GeocodeHit[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  const refreshListings = useCallback(async () => {
    try {
      const data = await fetchSavedListings();
      setSavedListings(data.listings);
      setDistrictAsking(data.district_summary);
    } catch {
      // Non-fatal
    }
  }, []);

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
    void refreshListings();
    return () => {
      active = false;
    };
  }, [refreshListings]);

  useEffect(() => {
    if (!city) return;
    let active = true;
    const req = customWeights
      ? scoreWithCustomWeights(city.city_id, customWeights)
      : fetchRegions(city.city_id, profileId);

    req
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
  }, [city, profileId, customWeights]);

  // Reverse Search filter effect (F-14)
  useEffect(() => {
    if (!city) return;
    const hasFilter = Boolean(maxRent.trim() || minGreen.trim() || maxTravel.trim());
    if (!hasFilter) {
      setFilteredIds(null);
      return;
    }
    let active = true;
    filterRegions({
      city_id: city.city_id,
      profile_id: profileId,
      max_rent_eur_sqm: maxRent.trim() ? parseFloat(maxRent) : null,
      min_green_space_pct: minGreen.trim() ? parseFloat(minGreen) : null,
      anchor_id: maxTravel.trim() ? anchorId : null,
      max_travel_minutes: maxTravel.trim() ? parseInt(maxTravel, 10) : null,
    })
      .then((res) => {
        if (!active) return;
        setFilteredIds(new Set(res.regions.map((r) => r.id)));
      })
      .catch(() => {
        if (!active) return;
        setFilteredIds(null);
      });
    return () => {
      active = false;
    };
  }, [city, profileId, maxRent, minGreen, anchorId, maxTravel]);

  // Lazy-load 100m Zensus rent grid
  useEffect(() => {
    if (!city || !showRentGrid || rentGrid) return;
    fetchRentGrid(city.city_id)
      .then((fc) => setRentGrid(fc))
      .catch(() => setRentGrid({ type: "FeatureCollection", features: [] }));
  }, [city, showRentGrid, rentGrid]);

  // Debounced address geocoding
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

  const activeMetricDef = useMemo(() => {
    if (!city || activeLayer === "__score__") return null;
    return city.metrics.find((m) => m.key === activeLayer) ?? null;
  }, [city, activeLayer]);

  const sortedRegions = useMemo(() => {
    const base = filteredIds ? regions.filter((r) => filteredIds.has(r.id)) : regions;
    return [...base].sort((a, b) => b.score.total_score - a.score.total_score);
  }, [regions, filteredIds]);

  const selectedRegion = useMemo(
    () => regions.find((r) => r.id === selectedRegionId) ?? null,
    [regions, selectedRegionId]
  );

  const comparedRegions = useMemo(
    () => regions.filter((r) => compareIds.includes(r.id)),
    [regions, compareIds]
  );

  const filteredSearchRegions = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return [];
    return regions
      .filter((r) => pickI18n(r.name_i18n, locale).toLowerCase().includes(q))
      .slice(0, 6);
  }, [regions, searchQuery, locale]);

  const legendStats = useMemo(() => {
    if (!regions.length) return { min: 0, max: 100 };
    const vals = regions.map((r) =>
      activeLayer === "__score__"
        ? r.score.total_score
        : (r.metrics[activeLayer]?.value ?? 0)
    );
    return { min: Math.min(...vals), max: Math.max(...vals) };
  }, [regions, activeLayer]);

  const activeWeights = useMemo(() => {
    if (customWeights) return customWeights;
    const prof = city?.profiles.find((p) => p.id === profileId) ?? city?.profiles[0];
    return prof?.weights ?? {};
  }, [city, profileId, customWeights]);

  const toggleCompare = (regionId: string) => {
    setCompareIds((prev) => {
      if (prev.includes(regionId)) return prev.filter((id) => id !== regionId);
      if (prev.length >= 4) return prev;
      return [...prev, regionId];
    });
  };

  const handleSelectRegion = (regionId: string) => {
    setSelectedRegionId(regionId);
    setActiveTab("explore");
    setSearchOpen(false);
  };

  const handleRadiusClick = async (lat: number, lon: number) => {
    if (!city) return;
    try {
      const res = await fetchRadiusAnalysis(lat, lon, 1000, city.city_id);
      setRadiusResult(res);
    } catch {
      // Ignore
    }
  };

  const ramp = getRamp(showRentGrid ? "rent_net_cold_eur_sqm" : activeLayer, theme === "dark");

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
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-[var(--bg-canvas)] text-[var(--ink)]">
      {/* Clean Minimal Top Header */}
      <header className="z-30 flex h-14 shrink-0 items-center justify-between gap-4 border-b border-[var(--border)] bg-[var(--surface-solid)] px-4">
        <div className="flex min-w-0 items-center gap-3">
          <div className="flex items-center gap-2">
            <span className="text-base font-semibold tracking-tight text-[var(--ink)]">orunly</span>
            <span className="rounded-md bg-[var(--surface-subtle)] px-2 py-0.5 text-[11px] font-medium text-[var(--ink-muted)]">
              {pickI18n(city.name_i18n, locale)}
            </span>
          </div>

          <div className="relative hidden sm:block">
            <div className="flex items-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)] px-3 py-1.5 transition focus-within:border-[var(--accent)]">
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
                className="w-52 bg-transparent text-xs text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:outline-none lg:w-64"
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

            {searchOpen && (filteredSearchRegions.length > 0 || addressHits.length > 0) && (
              <div className="glass-panel absolute left-0 right-0 top-10 z-40 overflow-hidden rounded-xl py-1">
                {filteredSearchRegions.length > 0 && (
                  <>
                    <div className="px-3.5 pt-1.5 pb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                      {t(locale, "districtsLabel")}
                    </div>
                    {filteredSearchRegions.map((r) => (
                      <button
                        key={r.id}
                        type="button"
                        onClick={() => {
                          handleSelectRegion(r.id);
                          setSearchQuery(pickI18n(r.name_i18n, locale));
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
                          if (h.region_id) handleSelectRegion(h.region_id);
                          setSearchQuery(h.display_name.split(",")[0] ?? h.display_name);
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
        </div>

        {/* Center Segmented Navigation */}
        <nav className="flex items-center gap-1 rounded-xl bg-[var(--surface-subtle)] p-1">
          <button
            type="button"
            onClick={() => setActiveTab("explore")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              activeTab === "explore"
                ? "bg-[var(--surface-solid)] text-[var(--ink)] shadow-xs"
                : "text-[var(--ink-muted)] hover:text-[var(--ink)]"
            }`}
          >
            <Compass className="h-3.5 w-3.5" />
            {t(locale, "tabExplore")}
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("advisor")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              activeTab === "advisor"
                ? "bg-[var(--surface-solid)] text-[var(--ink)] shadow-xs"
                : "text-[var(--ink-muted)] hover:text-[var(--ink)]"
            }`}
          >
            <Sparkles className="h-3.5 w-3.5" />
            {t(locale, "advisorTitle")}
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("listing")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              activeTab === "listing"
                ? "bg-[var(--surface-solid)] text-[var(--ink)] shadow-xs"
                : "text-[var(--ink-muted)] hover:text-[var(--ink)]"
            }`}
          >
            <FileSearch className="h-3.5 w-3.5" />
            {t(locale, "listingTitle")}
            {savedListings.length > 0 && (
              <span className="rounded bg-[var(--accent-soft)] px-1.5 text-[10px] font-semibold text-[var(--accent)]">
                {savedListings.length}
              </span>
            )}
          </button>
        </nav>

        {/* Right Utility Controls */}
        <div className="flex items-center gap-1.5">
          {compareIds.length >= 2 && (
            <button
              type="button"
              onClick={() => setShowCompare(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[var(--accent)] px-3 py-1.5 text-xs font-medium text-white transition hover:opacity-95"
            >
              <Scale className="h-3.5 w-3.5" />
              {t(locale, "compareOpen")} ({compareIds.length})
            </button>
          )}
          <button
            type="button"
            onClick={() => setLocale(locale === "en" ? "de" : "en")}
            className="rounded-lg px-2.5 py-1.5 text-[11px] font-semibold uppercase text-[var(--ink-muted)] transition hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
          >
            {locale === "en" ? "DE" : "EN"}
          </button>
          <button
            type="button"
            onClick={() => setTheme(theme === "light" ? "dark" : "light")}
            aria-label="Toggle theme"
            className="rounded-lg p-2 text-[var(--ink-muted)] transition hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
          >
            {theme === "light" ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
          </button>
          <button
            type="button"
            onClick={() => setShowSources(true)}
            aria-label={t(locale, "sourcesTitle")}
            className="rounded-lg p-2 text-[var(--ink-muted)] transition hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
          >
            <Info className="h-3.5 w-3.5" />
          </button>
        </div>
      </header>

      {/* Main Splitscreen Workspace */}
      <div className="flex min-h-0 flex-1 overflow-hidden">
        {/* Left Dashboard Panel */}
        <section className="flex w-full shrink-0 flex-col border-r border-[var(--border)] bg-[var(--surface-solid)] md:w-[420px] lg:w-[456px]">
          {activeTab === "explore" &&
            (selectedRegion ? (
              <DistrictPanel
                region={selectedRegion}
                metrics={city.metrics}
                sources={city.sources}
                locale={locale}
                isCompared={compareIds.includes(selectedRegion.id)}
                liveAskingSummary={districtAsking[selectedRegion.id] ?? null}
                onToggleCompare={toggleCompare}
                onBack={() => setSelectedRegionId(null)}
              />
            ) : (
              <div className="flex h-full flex-col">
                {/* Priority Profile + Custom Weights + Reverse Search Filters */}
                <div className="space-y-3 border-b border-[var(--border)] px-5 py-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                      {t(locale, "priorityProfile")}
                    </span>
                    <div className="flex items-center gap-3">
                      <button
                        type="button"
                        onClick={() => setFiltersOpen((v) => !v)}
                        className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--accent)] hover:underline"
                      >
                        <Filter className="h-3 w-3" />
                        {t(locale, "filtersLabel")}
                        {filteredIds !== null && ` (${filteredIds.size})`}
                      </button>
                      <button
                        type="button"
                        onClick={() => setWeightsOpen((v) => !v)}
                        className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--accent)] hover:underline"
                      >
                        <SlidersHorizontal className="h-3 w-3" />
                        {t(locale, "customWeights")}
                        {weightsOpen ? (
                          <ChevronUp className="h-3 w-3" />
                        ) : (
                          <ChevronDown className="h-3 w-3" />
                        )}
                      </button>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-1.5">
                    {city.profiles.map((p) => {
                      const active = !customWeights && profileId === p.id;
                      return (
                        <button
                          key={p.id}
                          type="button"
                          onClick={() => {
                            setCustomWeights(null);
                            setProfileId(p.id);
                          }}
                          className={`rounded-xl border px-3 py-2 text-left text-xs font-medium transition ${
                            active
                              ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent)]"
                              : "border-[var(--border)] bg-[var(--bg-canvas)]/50 text-[var(--ink)] hover:border-[var(--border-strong)]"
                          }`}
                        >
                          {pickI18n(p.name_i18n, locale)}
                        </button>
                      );
                    })}
                  </div>

                  {/* Reverse Search Filter Panel (F-14) */}
                  {filtersOpen && (
                    <div className="space-y-2.5 rounded-xl bg-[var(--surface-subtle)] p-3.5 text-xs">
                      <div className="grid grid-cols-2 gap-2">
                        <label className="space-y-1">
                          <span className="text-[10px] text-[var(--ink-muted)]">
                            {t(locale, "filterMaxRent")}
                          </span>
                          <input
                            type="number"
                            step="0.5"
                            value={maxRent}
                            onChange={(e) => setMaxRent(e.target.value)}
                            placeholder="e.g. 14.5"
                            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-solid)] px-2.5 py-1.5 text-xs focus:border-[var(--accent)] focus:outline-none"
                          />
                        </label>
                        <label className="space-y-1">
                          <span className="text-[10px] text-[var(--ink-muted)]">
                            {t(locale, "filterMinGreen")}
                          </span>
                          <input
                            type="number"
                            step="1"
                            value={minGreen}
                            onChange={(e) => setMinGreen(e.target.value)}
                            placeholder="e.g. 20"
                            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-solid)] px-2.5 py-1.5 text-xs focus:border-[var(--accent)] focus:outline-none"
                          />
                        </label>
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <label className="space-y-1">
                          <span className="text-[10px] text-[var(--ink-muted)]">Destination</span>
                          <select
                            value={anchorId}
                            onChange={(e) => setAnchorId(e.target.value)}
                            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-solid)] px-2 py-1.5 text-xs focus:border-[var(--accent)] focus:outline-none"
                          >
                            <option value="tum">TUM</option>
                            <option value="lmu">LMU</option>
                            <option value="marienplatz">Marienplatz</option>
                            <option value="hbf">München Hbf</option>
                          </select>
                        </label>
                        <label className="space-y-1">
                          <span className="text-[10px] text-[var(--ink-muted)]">
                            {t(locale, "filterMaxTime")}
                          </span>
                          <input
                            type="number"
                            step="5"
                            value={maxTravel}
                            onChange={(e) => setMaxTravel(e.target.value)}
                            placeholder="e.g. 25"
                            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-solid)] px-2.5 py-1.5 text-xs focus:border-[var(--accent)] focus:outline-none"
                          />
                        </label>
                      </div>
                      {filteredIds !== null && (
                        <button
                          type="button"
                          onClick={() => {
                            setMaxRent("");
                            setMinGreen("");
                            setMaxTravel("");
                          }}
                          className="text-[11px] font-medium text-[var(--ink-muted)] hover:text-[var(--ink)]"
                        >
                          {t(locale, "filterReset")}
                        </button>
                      )}
                    </div>
                  )}

                  {weightsOpen && (
                    <div className="space-y-2.5 rounded-xl bg-[var(--surface-subtle)] p-3.5">
                      {city.metrics.slice(0, 6).map((m) => {
                        const val = activeWeights[m.key] ?? 1.0;
                        return (
                          <div key={m.key} className="space-y-1">
                            <div className="flex justify-between text-[11px]">
                              <span className="text-[var(--ink)]">
                                {pickI18n(m.label_i18n, locale)}
                              </span>
                              <span className="tabular-nums text-[var(--ink-muted)]">
                                {val.toFixed(1)}×
                              </span>
                            </div>
                            <input
                              type="range"
                              min={0}
                              max={3}
                              step={0.1}
                              value={val}
                              onChange={(e) => {
                                const next = parseFloat(e.target.value);
                                setCustomWeights({ ...activeWeights, [m.key]: next });
                              }}
                              className="h-1.5 w-full cursor-pointer accent-[var(--accent)]"
                            />
                          </div>
                        );
                      })}
                      {customWeights && (
                        <button
                          type="button"
                          onClick={() => setCustomWeights(null)}
                          className="text-[11px] font-medium text-[var(--ink-muted)] hover:text-[var(--ink)]"
                        >
                          {t(locale, "resetWeights")}
                        </button>
                      )}
                    </div>
                  )}
                </div>

                {/* Ranked District Cards */}
                <div className="flex items-center justify-between px-5 pt-3 pb-2 text-[11px] text-[var(--ink-muted)]">
                  <span>{t(locale, "sortedByScore")}</span>
                  <span className="tabular-nums">
                    {sortedRegions.length} {t(locale, "districtsCount")}
                  </span>
                </div>

                <div className="flex-1 space-y-2 overflow-y-auto px-4 pb-5">
                  {sortedRegions.map((r, index) => {
                    const rent = r.metrics.rent_net_cold_eur_sqm?.value;
                    const transit = r.metrics.transit_score?.value;
                    const green = r.metrics.green_space_pct?.value;
                    const isHovered = hoveredRegionId === r.id;
                    const liveStats = districtAsking[r.id];

                    return (
                      <button
                        key={r.id}
                        type="button"
                        onMouseEnter={() => setHoveredRegionId(r.id)}
                        onMouseLeave={() => setHoveredRegionId(null)}
                        onClick={() => handleSelectRegion(r.id)}
                        className={`w-full rounded-xl border p-3.5 text-left transition ${
                          isHovered
                            ? "border-[var(--accent)] bg-[var(--accent-soft)]/50"
                            : "border-[var(--border)] bg-[var(--bg-canvas)]/50 hover:border-[var(--border-strong)]"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex min-w-0 items-center gap-2">
                            <span className="w-5 text-[11px] font-medium tabular-nums text-[var(--ink-muted)]">
                              {index + 1}
                            </span>
                            <span className="truncate text-xs font-semibold text-[var(--ink)]">
                              {pickI18n(r.name_i18n, locale)}
                            </span>
                          </div>
                          <span className="shrink-0 rounded-md bg-[var(--accent-soft)] px-2 py-0.5 text-xs font-semibold tabular-nums text-[var(--accent)]">
                            {formatNumber(r.score.total_score, locale, 1)}
                          </span>
                        </div>

                        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 pl-7 text-[11px] tabular-nums text-[var(--ink-muted)]">
                          {rent !== undefined && (
                            <span>{formatNumber(rent, locale, 2)} €/m²</span>
                          )}
                          {transit !== undefined && (
                            <span>ÖPNV {formatNumber(transit, locale, 0)}</span>
                          )}
                          {green !== undefined && (
                            <span>Green {formatNumber(green, locale, 1)}%</span>
                          )}
                          {liveStats && (
                            <span className="font-medium text-[var(--accent)]">
                              ★ {formatNumber(liveStats.avg_asking_eur_sqm, locale, 1)} € (
                              {liveStats.count})
                            </span>
                          )}
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}

          {activeTab === "advisor" && (
            <AdvisorDrawer cityId={city.city_id} profileId={profileId} locale={locale} />
          )}

          {activeTab === "listing" && (
            <ListingModal
              cityId={city.city_id}
              locale={locale}
              savedListings={savedListings}
              onRefreshListings={refreshListings}
              onSelectRegion={handleSelectRegion}
            />
          )}
        </section>

        {/* Right Spacious Interactive Map Pane */}
        <section className="relative hidden flex-1 md:block">
          <CityMap
            centerLat={city.center_lat}
            centerLon={city.center_lon}
            defaultZoom={city.default_zoom}
            regions={regions}
            filteredIds={filteredIds}
            rentGrid={rentGrid}
            showRentGrid={showRentGrid}
            savedListings={savedListings}
            radiusMode={radiusMode}
            radiusResult={radiusResult}
            activeLayer={activeLayer}
            activeMetricDef={activeMetricDef}
            selectedRegionId={selectedRegionId}
            hoveredRegionId={hoveredRegionId}
            compareIds={compareIds}
            theme={theme}
            locale={locale}
            onSelectRegion={handleSelectRegion}
            onHoverRegion={setHoveredRegionId}
            onRadiusClick={(lat, lon) => void handleRadiusClick(lat, lon)}
          />

          {/* Top-left subtle layer pills over map */}
          <div className="glass-panel absolute left-4 top-4 z-10 flex max-w-[calc(100%-2rem)] flex-wrap items-center gap-1 rounded-xl p-1.5">
            <button
              type="button"
              onClick={() => {
                setShowRentGrid(false);
                setActiveLayer("__score__");
              }}
              className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                !showRentGrid && activeLayer === "__score__"
                  ? "bg-[var(--accent)] text-white"
                  : "text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
              }`}
            >
              {t(locale, "overallScore")}
            </button>
            {city.metrics.slice(0, 6).map((m) => (
              <button
                key={m.key}
                type="button"
                onClick={() => {
                  setShowRentGrid(false);
                  setActiveLayer(m.key);
                }}
                className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                  !showRentGrid && activeLayer === m.key
                    ? "bg-[var(--accent)] text-white"
                    : "text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
                }`}
              >
                {pickI18n(m.label_i18n, locale)}
              </button>
            ))}

            <span className="mx-1 h-4 w-px bg-[var(--border-strong)]" />

            <button
              type="button"
              onClick={() => setShowRentGrid((v) => !v)}
              className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                showRentGrid
                  ? "bg-[var(--warn)] text-white"
                  : "text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
              }`}
            >
              <Grid2x2 className="h-3 w-3" />
              {t(locale, "grid100m")}
            </button>

            <button
              type="button"
              onClick={() => {
                setRadiusMode((v) => {
                  if (v) setRadiusResult(null);
                  return !v;
                });
              }}
              className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                radiusMode
                  ? "bg-[var(--accent)] text-white"
                  : "text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
              }`}
            >
              <CircleDot className="h-3 w-3" />
              {t(locale, "radiusMode")}
            </button>
          </div>

          {/* Radius Analysis Result Card (F-03) */}
          {radiusMode && (
            <div className="glass-panel absolute right-4 top-20 z-20 w-72 rounded-2xl p-4 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-[var(--ink)]">
                  {t(locale, "radiusTitle")}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setRadiusMode(false);
                    setRadiusResult(null);
                  }}
                  className="rounded p-0.5 text-[var(--ink-muted)] hover:text-[var(--ink)]"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>

              {!radiusResult ? (
                <p className="mt-2 text-[11px] text-[var(--ink-muted)]">
                  {t(locale, "radiusHint")}
                </p>
              ) : (
                <div className="mt-3 space-y-3">
                  <div className="text-[11px] font-medium text-[var(--accent)]">
                    {radiusResult.matched_region_name ?? "Munich"} · {radiusResult.zensus_cells}{" "}
                    cells (100m)
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <div className="rounded-lg bg-[var(--surface-subtle)] p-2">
                      <div className="text-[10px] text-[var(--ink-muted)]">
                        {t(locale, "zensus2022Avg")}
                      </div>
                      <div className="mt-0.5 font-semibold tabular-nums text-[var(--ink)]">
                        {radiusResult.avg_rent_2022_eur_sqm !== null
                          ? `${formatNumber(radiusResult.avg_rent_2022_eur_sqm, locale, 2)} €`
                          : "—"}
                      </div>
                    </div>
                    <div className="rounded-lg bg-[var(--surface-subtle)] p-2">
                      <div className="text-[10px] text-[var(--ink-muted)]">
                        {t(locale, "indexed2026Est")}
                      </div>
                      <div className="mt-0.5 font-semibold tabular-nums text-[var(--accent)]">
                        {radiusResult.indexed_rent_2026_est_eur_sqm !== null
                          ? `${formatNumber(radiusResult.indexed_rent_2026_est_eur_sqm, locale, 2)} €`
                          : "—"}
                      </div>
                    </div>
                  </div>

                  <div>
                    <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                      {t(locale, "travelTimes")}
                    </div>
                    <div className="grid grid-cols-2 gap-1.5 text-[11px] tabular-nums">
                      <span>Marienplatz: ~{radiusResult.travel_minutes.marienplatz} min</span>
                      <span>Hbf: ~{radiusResult.travel_minutes.hbf} min</span>
                      <span>TUM: ~{radiusResult.travel_minutes.tum} min</span>
                      <span>LMU: ~{radiusResult.travel_minutes.lmu} min</span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Bottom-left compact legend */}
          <div className="glass-panel absolute bottom-4 left-4 z-10 w-56 rounded-xl px-3.5 py-2.5">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
              {showRentGrid
                ? t(locale, "grid100m")
                : activeLayer === "__score__"
                  ? t(locale, "overallScore")
                  : activeMetricDef
                    ? pickI18n(activeMetricDef.label_i18n, locale)
                    : ""}
            </div>
            <div className="mt-1.5 flex h-1.5 w-full overflow-hidden rounded-full">
              {ramp.map((hex) => (
                <div key={hex} className="flex-1" style={{ backgroundColor: hex }} />
              ))}
            </div>
            <div className="mt-1 flex justify-between text-[10px] tabular-nums text-[var(--ink-muted)]">
              <span>
                {showRentGrid
                  ? "8,00 €/m²"
                  : `${formatNumber(
                      legendStats.min,
                      locale,
                      activeLayer === "__score__" ? 0 : (activeMetricDef?.decimals ?? 1)
                    )} ${activeLayer === "__score__" ? "" : (activeMetricDef?.unit ?? "")}`}
              </span>
              <span>
                {showRentGrid
                  ? "24,00+ €/m²"
                  : `${formatNumber(
                      legendStats.max,
                      locale,
                      activeLayer === "__score__" ? 0 : (activeMetricDef?.decimals ?? 1)
                    )} ${activeLayer === "__score__" ? "" : (activeMetricDef?.unit ?? "")}`}
              </span>
            </div>
          </div>
        </section>
      </div>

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
    </div>
  );
}
