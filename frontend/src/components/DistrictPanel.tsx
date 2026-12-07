"use client";

import { Check, Plus, X } from "lucide-react";
import type { Locale, MetricDef, RegionFeature, SourceItem } from "@/lib/types";
import { formatNumber, pickI18n, t } from "@/lib/i18n";

interface DistrictPanelProps {
  region: RegionFeature;
  metrics: MetricDef[];
  sources: SourceItem[];
  locale: Locale;
  isCompared: boolean;
  onToggleCompare: (regionId: string) => void;
  onClose: () => void;
}

export function DistrictPanel({
  region,
  metrics,
  sources,
  locale,
  isCompared,
  onToggleCompare,
  onClose,
}: DistrictPanelProps) {
  const sourceById = new Map(sources.map((s) => [s.id, s]));
  const metricByKey = new Map(metrics.map((m) => [m.key, m]));
  const breakdownByKey = new Map(region.score.breakdown.map((b) => [b.metric_key, b]));

  const districtNumber = region.external_ids.sb_nummer ?? "";

  return (
    <aside className="glass-panel fixed right-4 top-4 bottom-4 z-20 flex w-[380px] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-2xl">
      {/* Header */}
      <div className="flex items-start justify-between gap-3 border-b border-[var(--border)] px-5 py-4">
        <div className="min-w-0">
          <div className="text-[11px] font-medium uppercase tracking-wider text-[var(--ink-muted)]">
            {t(locale, "districtPrefix")} {districtNumber}
          </div>
          <h2 className="mt-0.5 truncate text-lg font-semibold leading-snug text-[var(--ink)]">
            {pickI18n(region.name_i18n, locale)}
          </h2>
        </div>

        <button
          type="button"
          onClick={onClose}
          aria-label={t(locale, "close")}
          className="rounded-lg p-1.5 text-[var(--ink-muted)] transition hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Scrollable dashboard body */}
      <div className="flex-1 space-y-5 overflow-y-auto px-5 py-4">
        {/* Overall Score + Compare Action */}
        <div className="flex items-center justify-between rounded-xl bg-[var(--surface-subtle)] px-4 py-3.5">
          <div>
            <div className="text-xs font-medium text-[var(--ink-muted)]">
              {t(locale, "overallScore")}
            </div>
            <div className="mt-0.5 flex items-baseline gap-1.5">
              <span className="text-3xl font-semibold tracking-tight text-[var(--ink)]">
                {formatNumber(region.score.total_score, locale, 1)}
              </span>
              <span className="text-xs text-[var(--ink-muted)]">/ 100</span>
            </div>
          </div>

          <button
            type="button"
            onClick={() => onToggleCompare(region.id)}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-medium transition ${
              isCompared
                ? "bg-[var(--accent)] text-white"
                : "border border-[var(--border-strong)] bg-[var(--surface-solid)] text-[var(--ink)] hover:border-[var(--accent)]"
            }`}
          >
            {isCompared ? <Check className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
            {t(locale, isCompared ? "compareAdded" : "compareAdd")}
          </button>
        </div>

        {/* Pros & Trade-offs */}
        <div className="grid grid-cols-2 gap-2.5">
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] p-3">
            <div className="text-[11px] font-semibold uppercase tracking-wide text-[var(--accent)]">
              {t(locale, "strengths")}
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {region.score.pros.length > 0 ? (
                region.score.pros.map((key) => {
                  const def = metricByKey.get(key);
                  return (
                    <span
                      key={key}
                      className="rounded-md bg-[var(--accent-soft)] px-2 py-0.5 text-[11px] font-medium text-[var(--accent)]"
                    >
                      {def ? pickI18n(def.label_i18n, locale) : key}
                    </span>
                  );
                })
              ) : (
                <span className="text-xs text-[var(--ink-muted)]">{t(locale, "noStrengths")}</span>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] p-3">
            <div className="text-[11px] font-semibold uppercase tracking-wide text-[var(--warn)]">
              {t(locale, "tradeoffs")}
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {region.score.cons.length > 0 ? (
                region.score.cons.map((key) => {
                  const def = metricByKey.get(key);
                  return (
                    <span
                      key={key}
                      className="rounded-md bg-[var(--warn-soft)] px-2 py-0.5 text-[11px] font-medium text-[var(--warn)]"
                    >
                      {def ? pickI18n(def.label_i18n, locale) : key}
                    </span>
                  );
                })
              ) : (
                <span className="text-xs text-[var(--ink-muted)]">{t(locale, "noTradeoffs")}</span>
              )}
            </div>
          </div>
        </div>

        {/* Metrics List */}
        <div>
          <div className="mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
            {t(locale, "metricsTitle")}
          </div>
          <div className="space-y-2.5">
            {metrics.map((mdef) => {
              const mv = region.metrics[mdef.key];
              if (!mv) return null;
              const breakdown = breakdownByKey.get(mdef.key);
              const pct = breakdown ? Math.round(breakdown.normalized_score) : 50;
              const src = sourceById.get(mv.source_id);

              return (
                <div
                  key={mdef.key}
                  className="rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] p-3.5"
                >
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="text-xs font-medium text-[var(--ink)]">
                      {pickI18n(mdef.label_i18n, locale)}
                    </span>
                    <span className="text-sm font-semibold tabular-nums text-[var(--ink)]">
                      {formatNumber(mv.value, locale, mdef.decimals)}{" "}
                      <span className="text-xs font-normal text-[var(--ink-muted)]">
                        {mdef.unit}
                      </span>
                    </span>
                  </div>

                  {/* Calm minimal progress bar */}
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-subtle)]">
                    <div
                      className="h-full rounded-full bg-[var(--accent)] transition-all duration-300"
                      style={{ width: `${Math.max(4, pct)}%` }}
                    />
                  </div>

                  <div className="mt-2 flex items-center justify-between gap-2 text-[10px] text-[var(--ink-muted)]">
                    <span className="truncate">{src?.name ?? mv.source_id}</span>
                    <span className="shrink-0">
                      {mv.period} ·{" "}
                      {mv.data_kind === "statistics"
                        ? t(locale, "statsTag")
                        : t(locale, "baselineTag")}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Footer disclaimer */}
      <div className="border-t border-[var(--border)] px-5 py-2.5 text-[10px] text-[var(--ink-muted)]">
        {t(locale, "disclaimer")}
      </div>
    </aside>
  );
}
