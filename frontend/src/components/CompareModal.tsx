"use client";

import { X } from "lucide-react";
import type { Locale, MetricDef, RegionFeature } from "@/lib/types";
import { formatNumber, pickI18n, t } from "@/lib/i18n";

interface CompareModalProps {
  regions: RegionFeature[];
  metrics: MetricDef[];
  locale: Locale;
  onRemove: (regionId: string) => void;
  onClose: () => void;
}

export function CompareModal({
  regions,
  metrics,
  locale,
  onRemove,
  onClose,
}: CompareModalProps) {
  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/35 p-4 backdrop-blur-sm">
      <div className="glass-panel max-h-[85vh] w-full max-w-4xl overflow-hidden rounded-2xl">
        <div className="flex items-center justify-between border-b border-[var(--border)] px-6 py-4">
          <h2 className="text-base font-semibold text-[var(--ink)]">
            {t(locale, "compareTitle")}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="overflow-x-auto p-6">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border)]">
                <th className="pb-3 pr-4 font-medium text-[var(--ink-muted)]">
                  {t(locale, "metricsTitle")}
                </th>
                {regions.map((r) => (
                  <th key={r.id} className="pb-3 px-3 font-semibold text-[var(--ink)]">
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate">{pickI18n(r.name_i18n, locale)}</span>
                      <button
                        type="button"
                        onClick={() => onRemove(r.id)}
                        className="rounded p-0.5 text-[var(--ink-muted)] hover:text-[var(--ink)]"
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              <tr className="bg-[var(--surface-subtle)]/60">
                <td className="py-3 pr-4 font-semibold text-[var(--ink)]">
                  {t(locale, "overallScore")}
                </td>
                {regions.map((r) => (
                  <td key={r.id} className="py-3 px-3 text-sm font-semibold text-[var(--accent)]">
                    {formatNumber(r.score.total_score, locale, 1)} / 100
                  </td>
                ))}
              </tr>
              {metrics.map((m) => (
                <tr key={m.key}>
                  <td className="py-3 pr-4 text-[var(--ink-muted)]">
                    {pickI18n(m.label_i18n, locale)}
                  </td>
                  {regions.map((r) => {
                    const mv = r.metrics[m.key];
                    return (
                      <td key={r.id} className="py-3 px-3 font-medium tabular-nums text-[var(--ink)]">
                        {mv
                          ? `${formatNumber(mv.value, locale, m.decimals)} ${m.unit}`
                          : "—"}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
