"use client";

import { useState } from "react";
import { Send, Sparkles } from "lucide-react";
import { askAdvisor } from "@/lib/api";
import { t } from "@/lib/i18n";
import type { AdvisorChatResponse, Locale } from "@/lib/types";

interface AdvisorDrawerProps {
  cityId: string;
  profileId: string;
  locale: Locale;
}

interface ChatTurn {
  question: string;
  reply: AdvisorChatResponse;
}

export function AdvisorDrawer({ cityId, profileId, locale }: AdvisorDrawerProps) {
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState(false);

  const sendQuestion = async (q: string) => {
    const trimmed = q.trim();
    if (!trimmed || busy) return;
    setBusy(true);
    setInput("");
    try {
      const reply = await askAdvisor(trimmed, locale, profileId, cityId);
      setTurns((prev) => [...prev, { question: trimmed, reply }]);
    } catch {
      // Handled gracefully
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void sendQuestion(input);
  };

  const starters = [
    t(locale, "advisorPrompt1"),
    t(locale, "advisorPrompt2"),
    t(locale, "advisorPrompt3"),
  ];

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-5 text-xs">
        {turns.length === 0 ? (
          <div className="space-y-4">
            <div className="rounded-xl bg-[var(--surface-subtle)] p-4">
              <div className="flex items-center gap-2 font-semibold text-[var(--ink)]">
                <Sparkles className="h-4 w-4 text-[var(--accent)]" />
                {t(locale, "advisorTitle")}
              </div>
              <p className="mt-1.5 leading-relaxed text-[var(--ink-muted)]">
                {t(locale, "advisorEmpty")}
              </p>
            </div>

            <div className="space-y-2">
              {starters.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => void sendQuestion(prompt)}
                  className="block w-full rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)]/60 px-3.5 py-2.5 text-left text-xs text-[var(--ink)] transition hover:border-[var(--accent)]"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          turns.map((turn, idx) => (
            <div key={idx} className="space-y-2.5">
              <div className="ml-8 rounded-xl bg-[var(--accent)] px-3.5 py-2.5 text-white">
                {turn.question}
              </div>
              <div className="mr-4 space-y-2 rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)]/70 p-3.5">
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
        className="flex items-center gap-2 border-t border-[var(--border)] px-4 py-3"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t(locale, "advisorPlaceholder")}
          className="flex-1 rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)] px-3.5 py-2 text-xs text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:border-[var(--accent)] focus:outline-none"
        />
        <button
          type="submit"
          disabled={busy || !input.trim()}
          className="inline-flex items-center gap-1.5 rounded-xl bg-[var(--accent)] px-3.5 py-2 text-xs font-medium text-white transition hover:opacity-95 disabled:opacity-50"
        >
          <Send className="h-3.5 w-3.5" />
          {t(locale, "advisorSend")}
        </button>
      </form>
    </div>
  );
}
