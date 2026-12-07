"use client";

import { useState } from "react";
import { ExternalLink, FileSearch, Mail, MapPin, Trash2 } from "lucide-react";
import { deleteSavedListing, saveListing, syncImapListings } from "@/lib/api";
import { formatNumber, t } from "@/lib/i18n";
import type { Locale, SavedListing } from "@/lib/types";

interface ListingModalProps {
  cityId: string;
  locale: Locale;
  savedListings: SavedListing[];
  onRefreshListings: () => Promise<void>;
  onSelectRegion: (regionId: string) => void;
}

export function ListingModal({
  cityId,
  locale,
  savedListings,
  onRefreshListings,
  onSelectRegion,
}: ListingModalProps) {
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [imapStatus, setImapStatus] = useState<string | null>(null);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (text.trim().length < 5 || busy) return;
    setBusy(true);
    try {
      await saveListing({
        text,
        title: title.trim() || null,
        url: url.trim() || null,
        city_id: cityId,
      });
      setTitle("");
      setText("");
      setUrl("");
      await onRefreshListings();
    } finally {
      setBusy(false);
    }
  };

  const handleImapSync = async () => {
    setBusy(true);
    setImapStatus(null);
    try {
      const res = await syncImapListings();
      setImapStatus(res.message);
      if (res.imported > 0) {
        await onRefreshListings();
      }
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (id: string) => {
    await deleteSavedListing(id);
    await onRefreshListings();
  };

  const verdictLabel = (v: string) => {
    if (v === "below_market") return t(locale, "verdictBelow");
    if (v === "fair_market") return t(locale, "verdictFair");
    if (v === "above_market") return t(locale, "verdictAbove");
    return t(locale, "verdictInsufficient");
  };

  return (
    <div className="flex h-full flex-col overflow-y-auto px-5 py-5">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-[var(--ink)]">
          <FileSearch className="h-4 w-4 text-[var(--accent)]" />
          {t(locale, "listingTitle")}
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={() => void handleImapSync()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-2.5 py-1.5 text-[11px] font-medium text-[var(--ink)] transition hover:border-[var(--accent)] disabled:opacity-50"
        >
          <Mail className="h-3 w-3 text-[var(--accent)]" />
          {t(locale, "syncImapBtn")}
        </button>
      </div>

      {imapStatus && (
        <div className="mt-2.5 rounded-lg bg-[var(--surface-subtle)] px-3 py-2 text-[11px] text-[var(--ink-muted)]">
          {imapStatus}
        </div>
      )}

      <form onSubmit={handleSave} className="mt-3.5 space-y-2.5">
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Title (optional, e.g. Schwabing 2-Zi Altbau)"
          className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)] px-3.5 py-2 text-xs text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:border-[var(--accent)] focus:outline-none"
        />
        <textarea
          rows={3}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={t(locale, "listingPlaceholder")}
          className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)] p-3 text-xs leading-relaxed text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:border-[var(--accent)] focus:outline-none"
        />
        <input
          type="url"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder={t(locale, "listingUrlPlaceholder")}
          className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)] px-3.5 py-2 text-xs text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:border-[var(--accent)] focus:outline-none"
        />
        <button
          type="submit"
          disabled={busy || text.trim().length < 5}
          className="w-full rounded-xl bg-[var(--accent)] py-2.5 text-xs font-medium text-white transition hover:opacity-95 disabled:opacity-50"
        >
          {t(locale, "saveListingBtn")}
        </button>
      </form>

      {/* Saved Real Listings Feed */}
      <div className="mt-6">
        <div className="mb-2.5 flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
          <span>{t(locale, "savedListingsTitle")}</span>
          <span>{savedListings.length}</span>
        </div>

        {savedListings.length === 0 ? (
          <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)]/50 p-4 text-xs text-[var(--ink-muted)]">
            {t(locale, "noSavedListings")}
          </div>
        ) : (
          <div className="space-y-2.5">
            {savedListings.map((item) => (
              <div
                key={item.id}
                className="rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)]/60 p-3.5 text-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="truncate font-semibold text-[var(--ink)]">{item.title}</div>
                    <div className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                      {item.matched_region_name ?? "Munich"}
                      {item.portal ? ` · ${item.portal}` : ""}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleDelete(item.id)}
                    aria-label="Delete listing"
                    className="rounded p-1 text-[var(--ink-muted)] hover:text-[var(--warn)]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>

                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 tabular-nums">
                    {item.price_per_sqm !== null && (
                      <span className="font-semibold text-[var(--ink)]">
                        {formatNumber(item.price_per_sqm, locale, 2)} €/m²
                      </span>
                    )}
                    {item.delta_pct !== null && (
                      <span className="text-[11px] text-[var(--ink-muted)]">
                        ({item.delta_pct > 0 ? "+" : ""}
                        {formatNumber(item.delta_pct, locale, 1)}% vs Zensus)
                      </span>
                    )}
                  </div>
                  <span
                    className={`rounded-md px-2 py-0.5 text-[10px] font-medium ${
                      item.verdict === "above_market"
                        ? "bg-[var(--warn-soft)] text-[var(--warn)]"
                        : "bg-[var(--accent-soft)] text-[var(--accent)]"
                    }`}
                  >
                    {verdictLabel(item.verdict)}
                  </span>
                </div>

                <div className="mt-2.5 flex items-center gap-3 text-[11px]">
                  {item.matched_region_id && (
                    <button
                      type="button"
                      onClick={() => onSelectRegion(item.matched_region_id as string)}
                      className="inline-flex items-center gap-1 font-medium text-[var(--accent)] hover:underline"
                    >
                      <MapPin className="h-3 w-3" />
                      {t(locale, "listingShowOnMap")}
                    </button>
                  )}
                  {item.url && (
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[var(--ink-muted)] hover:text-[var(--ink)]"
                    >
                      <ExternalLink className="h-3 w-3" />
                      Link
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
