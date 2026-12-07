import type {
  AdvisorChatResponse,
  CityPack,
  GeocodeHit,
  ImapSyncResponse,
  ListingAnalyzeResponse,
  Locale,
  RadiusAnalysis,
  RegionsCollection,
  SavedListing,
  SavedListingsCollection,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, { cache: "no-store", ...init });
  if (!res.ok) {
    throw new Error(`API error ${res.status}`);
  }
  return (await res.json()) as T;
}

export async function fetchCities(): Promise<CityPack[]> {
  return fetchJson<CityPack[]>("/api/v1/cities");
}

export async function fetchRegions(
  cityId: string,
  profileId: string
): Promise<RegionsCollection> {
  const params = new URLSearchParams({ city_id: cityId, profile_id: profileId });
  return fetchJson<RegionsCollection>(`/api/v1/regions?${params.toString()}`);
}

export async function scoreWithCustomWeights(
  cityId: string,
  weights: Record<string, number>
): Promise<RegionsCollection> {
  return fetchJson<RegionsCollection>("/api/v1/regions/score", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ city_id: cityId, weights }),
  });
}

export async function fetchRentGrid(cityId: string): Promise<GeoJSON.FeatureCollection> {
  const params = new URLSearchParams({ city_id: cityId });
  return fetchJson<GeoJSON.FeatureCollection>(`/api/v1/layers/rent-grid?${params.toString()}`);
}

export async function searchAddress(query: string, cityId: string): Promise<GeocodeHit[]> {
  const params = new URLSearchParams({ q: query, city_id: cityId });
  return fetchJson<GeocodeHit[]>(`/api/v1/geo/search?${params.toString()}`);
}

export async function askAdvisor(
  question: string,
  locale: Locale,
  profileId: string,
  cityId: string
): Promise<AdvisorChatResponse> {
  return fetchJson<AdvisorChatResponse>("/api/v1/ai/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      locale,
      profile_id: profileId,
      city_id: cityId,
    }),
  });
}

export async function analyzeListing(
  text: string,
  url: string | null,
  profileId: string,
  cityId: string
): Promise<ListingAnalyzeResponse> {
  return fetchJson<ListingAnalyzeResponse>("/api/v1/listings/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      text,
      url: url || null,
      profile_id: profileId,
      city_id: cityId,
    }),
  });
}

export async function filterRegions(payload: {
  city_id: string;
  profile_id: string;
  max_rent_eur_sqm?: number | null;
  min_green_space_pct?: number | null;
  anchor_id?: string | null;
  max_travel_minutes?: number | null;
}): Promise<RegionsCollection> {
  return fetchJson<RegionsCollection>("/api/v1/regions/filter", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function fetchRadiusAnalysis(
  lat: number,
  lon: number,
  radiusM: number,
  cityId: string
): Promise<RadiusAnalysis> {
  const params = new URLSearchParams({
    lat: String(lat),
    lon: String(lon),
    radius_m: String(radiusM),
    city_id: cityId,
  });
  return fetchJson<RadiusAnalysis>(`/api/v1/geo/radius?${params.toString()}`);
}

export async function fetchSavedListings(): Promise<SavedListingsCollection> {
  return fetchJson<SavedListingsCollection>("/api/v1/listings");
}

export async function saveListing(payload: {
  text: string;
  title?: string | null;
  url?: string | null;
  city_id: string;
}): Promise<SavedListing> {
  return fetchJson<SavedListing>("/api/v1/listings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function deleteSavedListing(id: string): Promise<void> {
  await fetchJson(`/api/v1/listings/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export async function syncImapListings(): Promise<ImapSyncResponse> {
  return fetchJson<ImapSyncResponse>("/api/v1/listings/sync-imap", { method: "POST" });
}
