import type { Locale } from "./types";

export const MESSAGES: Record<Locale, Record<string, string>> = {
  en: {
    searchPlaceholder: "Search district in Munich…",
    overallScore: "Overall Score",
    heatmapLayer: "Map Layer",
    priorityProfile: "Priority Profile",
    districtPrefix: "District",
    strengths: "Strengths",
    tradeoffs: "Trade-offs",
    metricsTitle: "Key Indicators",
    compareAdd: "Compare",
    compareAdded: "In comparison",
    compareOpen: "Compare",
    compareTitle: "District Comparison",
    compareClear: "Clear",
    sourcesTitle: "Data Sources & Licenses",
    sourcesHint: "Sources",
    close: "Close",
    noStrengths: "Balanced across indicators",
    noTradeoffs: "No major weak spots",
    clickHint: "Select any district on the map to explore transparent metrics",
    loading: "Loading Munich map data…",
    errorTitle: "Backend not reachable",
    errorSubtitle: "Start the FastAPI backend on port 8000 and refresh.",
    disclaimer: "Reference statistics only — not financial or legal advice.",
    period: "Period",
    baselineTag: "Baseline",
    statsTag: "Official stats",
    low: "Lower",
    high: "Higher",
  },
  de: {
    searchPlaceholder: "Stadtbezirk in München suchen…",
    overallScore: "Gesamtbewertung",
    heatmapLayer: "Kartenebene",
    priorityProfile: "Prioritätsprofil",
    districtPrefix: "Stadtbezirk",
    strengths: "Stärken",
    tradeoffs: "Kompromisse",
    metricsTitle: "Kennzahlen",
    compareAdd: "Vergleichen",
    compareAdded: "Im Vergleich",
    compareOpen: "Vergleichen",
    compareTitle: "Bezirksvergleich",
    compareClear: "Leeren",
    sourcesTitle: "Datenquellen & Lizenzen",
    sourcesHint: "Quellen",
    close: "Schließen",
    noStrengths: "Ausgewogen über alle Indikatoren",
    noTradeoffs: "Keine deutlichen Schwächen",
    clickHint: "Wählen Sie einen Stadtbezirk auf der Karte für detaillierte Kennzahlen",
    loading: "Münchner Kartendaten werden geladen…",
    errorTitle: "Backend nicht erreichbar",
    errorSubtitle: "Starten Sie das FastAPI-Backend auf Port 8000 und laden Sie neu.",
    disclaimer: "Nur Orientierungsdaten – keine Finanz- oder Rechtsberatung.",
    period: "Zeitraum",
    baselineTag: "Schätzung",
    statsTag: "Amtl. Statistik",
    low: "Niedriger",
    high: "Höher",
  },
};

export function t(locale: Locale, key: string): string {
  return MESSAGES[locale][key] ?? MESSAGES.en[key] ?? key;
}

export function pickI18n(map: Record<string, string>, locale: Locale): string {
  return map[locale] ?? map.en ?? map.de ?? "";
}

export function formatNumber(value: number, locale: Locale, decimals: number): string {
  return new Intl.NumberFormat(locale === "de" ? "de-DE" : "en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}
