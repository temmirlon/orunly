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
