/**
 * Calm, editorial color ramps for choropleth heatmap layers.
 * Avoids harsh saturated neon hues to preserve visual serenity.
 */

export const SCORE_RAMP = [
  "#E5E2D9",
  "#C7D8CF",
  "#93B5A5",
  "#5D8A78",
  "#2F5D50",
] as const;

export const RENT_RAMP = [
  "#CFE0D5",
  "#DFDFC9",
  "#E3CCB4",
  "#D4A387",
  "#B5725C",
] as const;

export const SCORE_RAMP_DARK = [
  "#2B3034",
  "#2F4540",
  "#3E6659",
  "#558B78",
  "#78B39E",
] as const;

export const RENT_RAMP_DARK = [
  "#38574A",
  "#58614B",
  "#7C6950",
  "#9A674F",
  "#B86A54",
] as const;

export function getRamp(layerKey: string, isDark: boolean): readonly string[] {
  const isPrice = layerKey === "rent_net_cold_eur_sqm";
  if (isDark) {
    return isPrice ? RENT_RAMP_DARK : SCORE_RAMP_DARK;
  }
  return isPrice ? RENT_RAMP : SCORE_RAMP;
}

export function interpolateColor(
  value: number,
  min: number,
  max: number,
  ramp: readonly string[]
): string {
  if (max <= min) return ramp[Math.floor(ramp.length / 2)];
  const ratio = Math.max(0, Math.min(1, (value - min) / (max - min)));
  const index = Math.min(ramp.length - 1, Math.floor(ratio * ramp.length));
  return ramp[index];
}
