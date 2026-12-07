import type { CityPack, RegionsCollection } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function fetchJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, { cache: "no-store" });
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
