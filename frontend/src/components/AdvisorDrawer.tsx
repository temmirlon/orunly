"use client";

import { useState } from "react";
import { Send, Sparkles, X } from "lucide-react";
import { askAdvisor } from "@/lib/api";
import { t } from "@/lib/i18n";
import type { AdvisorChatResponse, Locale } from "@/lib/types";

interface AdvisorDrawerProps {
  cityId: string;
  profileId: string;
  locale: Locale;
  onClose: () => void;
}

interface ChatTurn {
  question: string;
  reply: AdvisorChatResponse;
}

export function AdvisorDrawer({ cityId, profileId, locale, onClose }: AdvisorDrawerProps) {
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = input.trim();
    if (!q || busy) return;
    setBusy(true);
    setInput("");
    try {
      const reply = await askAdvisor(q, locale, profileId, cityId);
      setTurns((prev) => [...prev, { question: q, reply }]);
    } catch {
      // Ignore transient errors cleanly
    } finally {
      setBusy(false);
    }
  };

  return (
    <aside className="glass-panel fixed right-4 top-4 bottom-4 z-30 flex w-[390px] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-2xl">
      <div className="flex items-center justify-between border-b border-[var(--border)] px-5 py-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-[var(--ink)]">
          <Sparkles className="h-4 w-4 text-[var(--accent)]" />
          {t(locale, "advisorTitle")}
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-lg p-1.5 text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4 text-xs">
        {turns.length === 0 ? (
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] p-4 text-[var(--ink-muted)]">
            {t(locale, "advisorEmpty")}
          </div>
        ) : (
          turns.map((turn, idx) => (
            <div key={idx} className="space-y-2">
              <div className="ml-6 rounded-xl bg-[var(--accent)] px-3.5 py-2.5 text-white">
                {turn.question}
              </div>
              <div className="mr-4 space-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] p-3.5">
                <div className="whitespace-pre-wrap leading-relaxed text-[var(--ink)]">
                  {turn.reply.answer}
                </div>
                {turn.reply.cited_sources.length > 0 && (
                  <div className="flex flex-wrap gap-1 pt-1">
                    {turn.reply.cited_sources.map((src) => (
                      <span
                        key={src}
                        className="rounded bg-[var(--surface-subtle)] px-1.5 py-0.5 text-[10px] text-[var(--ink-muted)]"
                      >
                        {src}
                      </span>
                    ))}
                  </div>
                )}
                <div className="border-t border-[var(--border)] pt-2 text-[10px] text-[var(--ink-muted)]">
                  {turn.reply.disclaimer}
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      <form
        onSubmit={handleSubmit}
        className="flex items-center gap-2 border-t border-[var(--border)] p-3.5"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t(locale, "advisorPlaceholder")}
          className="flex-1 rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] px-3 py-2 text-xs text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:border-[var(--accent)] focus:outline-none"
        />
        <button
          type="submit"
          disabled={busy || !input.trim()}
          className="inline-flex items-center gap-1 rounded-xl bg-[var(--accent)] px-3.5 py-2 text-xs font-medium text-white disabled:opacity-50"
        >
          <Send className="h-3.5 w-3.5" />
          {t(locale, "advisorSend")}
        </button>
      </form>
    </aside>
  );
}
