export type Locale = "en" | "de";
export type ThemeMode = "light" | "dark";

export interface SourceItem {
  id: string;
  name: string;
  url: string;
  license: string;
  attribution: string;
  terms_status: string;
}

export interface MetricDef {
  key: string;
  category: string;
  unit: string;
  higher_is_better: boolean;
  decimals: number;
  label_i18n: Record<string, string>;
  description_i18n: Record<string, string>;
}

export interface ScoreProfile {
  id: string;
  name_i18n: Record<string, string>;
  weights: Record<string, number>;
}

export interface CityPack {
  city_id: string;
  country_code: string;
  name_i18n: Record<string, string>;
  currency: string;
  default_locale: string;
  center_lat: number;
  center_lon: number;
  default_zoom: number;
  metrics: MetricDef[];
  profiles: ScoreProfile[];
  sources: SourceItem[];
}

export interface MetricValue {
  metric_key: string;
  value: number;
  period: string;
  source_id: string;
  fetched_at: string;
  confidence: string;
  data_kind: string;
}

export interface MetricScoreBreakdown {
  metric_key: string;
  raw_value: number;
  normalized_score: number;
  weight: number;
  weighted_contribution: number;
}

export interface RegionScore {
  total_score: number;
  breakdown: MetricScoreBreakdown[];
  pros: string[];
  cons: string[];
}

export interface RegionFeature {
  id: string;
  level: string;
  name_i18n: Record<string, string>;
  center_lat: number;
  center_lon: number;
  external_ids: Record<string, string>;
  geometry: GeoJSON.Geometry | null;
  metrics: Record<string, MetricValue>;
  score: RegionScore;
}

export interface RegionsCollection {
  city_id: string;
  profile_id: string;
  regions: RegionFeature[];
}

export interface GeocodeHit {
  display_name: string;
  lat: number;
  lon: number;
  region_id: string | null;
  region_name: string | null;
  source: string;
}

export interface AdvisorChatResponse {
  answer: string;
  mode: string;
  model: string;
  cited_sources: string[];
  tools_used: string[];
  disclaimer: string;
  degraded_reason: string | null;
}

export interface ListingAnalyzeResponse {
  rent_eur: number | null;
  area_sqm: number | null;
  rooms: number | null;
  postal_code: string | null;
  portal: string | null;
  price_per_sqm: number | null;
  matched_region_id: string | null;
  matched_region_name: string | null;
  district_avg_rent_eur_sqm: number | null;
  delta_pct: number | null;
  verdict: string;
  district_score: number | null;
  pros: string[];
  cons: string[];
}

export interface RadiusAnalysis {
  lat: number;
  lon: number;
  radius_m: number;
  matched_region_id: string | null;
  matched_region_name: string | null;
  zensus_cells: number;
  total_units: number;
  avg_rent_2022_eur_sqm: number | null;
  indexed_rent_2026_est_eur_sqm: number | null;
  min_rent_2022_eur_sqm: number | null;
  max_rent_2022_eur_sqm: number | null;
  travel_minutes: Record<string, number>;
}

export interface SavedListing {
  id: string;
  title: string;
  url: string | null;
  portal: string | null;
  rent_eur: number | null;
  area_sqm: number | null;
  rooms: number | null;
  postal_code: string | null;
  price_per_sqm: number | null;
  matched_region_id: string | null;
  matched_region_name: string | null;
  district_avg_rent_eur_sqm: number | null;
  delta_pct: number | null;
  verdict: string;
  lat: number | null;
  lon: number | null;
  source_channel: string;
  created_at: string;
}

export interface SavedListingsCollection {
  listings: SavedListing[];
  district_summary: Record<string, { avg_asking_eur_sqm: number; count: number }>;
}

export interface ImapSyncResponse {
  configured: boolean;
  imported: number;
  skipped_duplicates: number;
  message: string;
}
