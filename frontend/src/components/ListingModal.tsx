"use client";

import { useState } from "react";
import { FileSearch, MapPin, X } from "lucide-react";
import { analyzeListing } from "@/lib/api";
import { formatNumber, t } from "@/lib/i18n";
import type { ListingAnalyzeResponse, Locale } from "@/lib/types";

interface ListingModalProps {
  cityId: string;
  profileId: string;
  locale: Locale;
  onSelectRegion: (regionId: string) => void;
  onClose: () => void;
}

export function ListingModal({
  cityId,
  profileId,
  locale,
  onSelectRegion,
  onClose,
}: ListingModalProps) {
  const [text, setText] = useState("");
  const [url, setUrl] = useState("");
  const [result, setResult] = useState<ListingAnalyzeResponse | null>(null);
  const [busy, setBusy] = useState(false);

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (text.trim().length < 5 || busy) return;
    setBusy(true);
    try {
      const data = await analyzeListing(text, url.trim() || null, profileId, cityId);
      setResult(data);
    } finally {
      setBusy(false);
    }
  };

  const verdictLabel = (v: string) => {
    if (v === "below_market") return t(locale, "verdictBelow");
    if (v === "fair_market") return t(locale, "verdictFair");
    if (v === "above_market") return t(locale, "verdictAbove");
    return t(locale, "verdictInsufficient");
  };

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/35 p-4 backdrop-blur-sm">
      <div className="glass-panel w-full max-w-xl rounded-2xl p-6">
        <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-[var(--ink)]">
            <FileSearch className="h-4 w-4 text-[var(--accent)]" />
            {t(locale, "listingTitle")}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-[var(--ink-muted)] hover:text-[var(--ink)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleAnalyze} className="mt-4 space-y-3">
          <textarea
            rows={4}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={t(locale, "listingPlaceholder")}
            className="w-full rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] p-3 text-xs text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:border-[var(--accent)] focus:outline-none"
          />
          <div className="flex gap-2">
            <input
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder={t(locale, "listingUrlPlaceholder")}
              className="flex-1 rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] px-3 py-2 text-xs text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:border-[var(--accent)] focus:outline-none"
            />
            <button
              type="submit"
              disabled={busy || text.trim().length < 5}
              className="rounded-xl bg-[var(--accent)] px-4 py-2 text-xs font-medium text-white disabled:opacity-50"
            >
              {t(locale, "listingAnalyze")}
            </button>
          </div>
        </form>

        {result && (
          <div className="mt-4 space-y-3 rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] p-4 text-xs">
            <div className="flex items-center justify-between gap-2">
              <div className="font-semibold text-[var(--ink)]">
                {result.matched_region_name ?? "—"}
                {result.portal ? ` · ${result.portal}` : ""}
              </div>
              <span
                className={`rounded-md px-2 py-0.5 text-[11px] font-medium ${
                  result.verdict === "above_market"
                    ? "bg-[var(--warn-soft)] text-[var(--warn)]"
                    : "bg-[var(--accent-soft)] text-[var(--accent)]"
                }`}
              >
                {verdictLabel(result.verdict)}
              </span>
            </div>

            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="rounded-lg bg-[var(--surface-subtle)] p-2.5">
                <div className="text-[10px] text-[var(--ink-muted)]">Listing €/m²</div>
                <div className="mt-0.5 text-sm font-semibold text-[var(--ink)]">
                  {result.price_per_sqm !== null
                    ? `${formatNumber(result.price_per_sqm, locale, 2)} €`
                    : "—"}
                </div>
              </div>
              <div className="rounded-lg bg-[var(--surface-subtle)] p-2.5">
                <div className="text-[10px] text-[var(--ink-muted)]">District Avg.</div>
                <div className="mt-0.5 text-sm font-semibold text-[var(--ink)]">
                  {result.district_avg_rent_eur_sqm !== null
                    ? `${formatNumber(result.district_avg_rent_eur_sqm, locale, 2)} €`
                    : "—"}
                </div>
              </div>
              <div className="rounded-lg bg-[var(--surface-subtle)] p-2.5">
                <div className="text-[10px] text-[var(--ink-muted)]">Delta</div>
                <div className="mt-0.5 text-sm font-semibold text-[var(--ink)]">
                  {result.delta_pct !== null
                    ? `${result.delta_pct > 0 ? "+" : ""}${formatNumber(result.delta_pct, locale, 1)}%`
                    : "—"}
                </div>
              </div>
            </div>

            {result.matched_region_id && (
              <button
                type="button"
                onClick={() => {
                  onSelectRegion(result.matched_region_id as string);
                  onClose();
                }}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--accent)] hover:underline"
              >
                <MapPin className="h-3.5 w-3.5" />
                {t(locale, "listingShowOnMap")}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
