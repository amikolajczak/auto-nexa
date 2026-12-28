import { FormEvent, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Link, useLocation, useNavigate } from "react-router";
import * as api from "../api/client";
import I18nForm from "./I18nForm";
import { useI18n } from "../i18n";
import { useAuth } from "../state/auth";
import { useCopilot } from "../state/copilot";

type Props = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
};

function ThinkingSpinner({ light = false }: { light?: boolean }) {
  const border = light ? "rgba(255,255,255,0.35)" : "#cbd5e1";
  const top = light ? "#fff" : "#0d9488";
  return (
    <span
      aria-hidden
      style={{
        display: "inline-block",
        width: 14,
        height: 14,
        flexShrink: 0,
        borderRadius: "9999px",
        border: `2px solid ${border}`,
        borderTopColor: top,
        animation: "ac-copilot-spin 0.7s linear infinite",
      }}
    />
  );
}

export default function CopilotPanel({ open, onOpenChange }: Props) {
  const { t, lang, setLang } = useI18n();
  const { token } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const {
    messages,
    setMessages,
    draft,
    mergeDraft,
    filters,
    applyBuyFilters,
    threadId,
    setThreadId,
    resetChat,
    chatEpoch,
  } = useCopilot();
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const epochRef = useRef(chatEpoch);
  // Lets “clear chat” stop a running turn; the server then cancels it and stores nothing.
  const abortRef = useRef<AbortController | null>(null);

  const loginNext = `/login?next=${encodeURIComponent(location.pathname + location.search)}`;
  const canClear = messages.some((m) => !m.welcome);

  useEffect(() => {
    epochRef.current = chatEpoch;
  }, [chatEpoch]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy, open]);

  function onClearChat() {
    abortRef.current?.abort();
    setInput("");
    setBusy(false);
    resetChat();
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!token || !input.trim() || busy) return;
    const userMsg = input.trim();
    const thinkingLabel = t("copilot.thinking");
    const epochAtStart = chatEpoch;

    flushSync(() => {
      setInput("");
      setBusy(true);
      setMessages((m) => [
        ...m.filter((x) => !x.pending),
        { role: "user", content: userMsg },
        { role: "assistant", content: thinkingLabel, pending: true },
      ]);
    });

    try {
      // The server keeps the conversation; only the thread id goes back and forth. Answer
      // text streams into the pending row; the final reply then replaces it.
      let streamed = "";
      const controller = new AbortController();
      abortRef.current = controller;
      const res = await api.copilotTurnStream(
        token,
        { message: userMsg, threadId, draft, search: filters, lang },
        (text) => {
          if (epochRef.current !== epochAtStart) return;
          streamed += text;
          setMessages((m) => [
            ...m.filter((x) => !x.pending),
            { role: "assistant", content: streamed, pending: true, streaming: true },
          ]);
        },
        controller.signal,
      );

      if (epochRef.current !== epochAtStart) return;
      setThreadId(res.thread_id);

      setMessages((m) => [
        ...m.filter((x) => !x.pending),
        {
          role: "assistant",
          content: res.assistant_message,
          sources: res.sources,
          answerLanguage: res.answer_language ?? undefined,
        },
      ]);

      if (res.intent === "sell_listing") {
        if (res.listing_draft) mergeDraft(res.listing_draft);
        if (location.pathname !== "/sell") navigate("/sell");
        return;
      }

      if (res.intent === "buy_search" && res.filters) {
        applyBuyFilters(res.filters);
        if (location.pathname !== "/") navigate("/");
      }
    } catch (err) {
      if (epochRef.current !== epochAtStart) return;
      const raw = err instanceof Error ? err.message : String(err);
      const msg = raw === "Failed to fetch" || /network|fetch/i.test(raw) ? t("copilot.networkError") : raw;
      setMessages((m) => [
        ...m.filter((x) => !x.pending),
        {
          role: "assistant",
          content: t("copilot.error", { msg }),
        },
      ]);
    } finally {
      if (epochRef.current === epochAtStart) setBusy(false);
    }
  }

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => onOpenChange(true)}
        className="fixed bottom-4 right-4 z-40 rounded-full bg-accent px-5 py-3 text-sm font-semibold text-white shadow-lg hover:brightness-110"
        aria-label={t("copilot.open")}
      >
        Copilot
      </button>
    );
  }

  return (
    <aside
      className="fixed inset-x-2 bottom-2 z-40 flex h-[min(80dvh,560px)] flex-col rounded-2xl border border-slate-200 bg-white shadow-xl lg:inset-x-auto lg:bottom-4 lg:right-4 lg:h-[min(70vh,560px)] lg:w-[340px]"
      aria-label="Copilot"
    >
      <style>{`@keyframes ac-copilot-spin{to{transform:rotate(360deg)}}`}</style>
      <div className="flex items-start justify-between gap-2 border-b border-slate-100 px-4 py-3">
        <div>
          <h2 className="font-display text-lg font-semibold">Copilot</h2>
          <p className="text-xs text-slate-500">{t("copilot.subtitle")}</p>
        </div>
        <div className="flex items-center gap-0.5">
          {token && (
            <button
              type="button"
              onClick={onClearChat}
              disabled={!canClear && !busy}
              className="rounded-lg px-2 py-1 text-sm text-slate-500 hover:bg-slate-100 hover:text-ink disabled:cursor-not-allowed disabled:opacity-40"
              aria-label={t("copilot.clear")}
              title={t("copilot.clearTitle")}
            >
              {t("copilot.clear")}
            </button>
          )}
          <button
            type="button"
            onClick={() => onOpenChange(false)}
            className="rounded-lg px-2 py-1 text-lg leading-none text-slate-500 hover:bg-slate-100 hover:text-ink"
            aria-label={t("copilot.minimize")}
            title={t("copilot.minimizeTitle")}
          >
            −
          </button>
        </div>
      </div>

      {!token ? (
        <div className="flex flex-1 flex-col items-start justify-center gap-3 px-4 py-6 text-sm text-slate-700">
          <p>{t("copilot.loginRequired")}</p>
          <Link to={loginNext} className="rounded-xl bg-accent px-4 py-2 font-medium text-white">
            {t("copilot.login")}
          </Link>
          <Link to="/register" className="text-sm text-accent underline">
            {t("copilot.register")}
          </Link>
        </div>
      ) : (
        <>
          <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 py-3 text-sm">
            {messages.map((m, i) => (
              <div
                key={i}
                className={`rounded-xl px-3 py-2 ${
                  m.role === "user" ? "ml-8 bg-accent/10" : "mr-4 bg-slate-50"
                } ${m.pending ? "border border-dashed border-accent/40 text-slate-600" : ""}`}
                role={m.pending ? "status" : undefined}
                aria-live={m.pending ? "polite" : undefined}
                aria-busy={m.pending ? true : undefined}
              >
                {m.pending && m.streaming ? (
                  <p className="whitespace-pre-wrap">
                    {m.content}
                    <span aria-hidden className="ml-0.5 inline-block animate-pulse text-accent">
                      ▍
                    </span>
                  </p>
                ) : m.pending ? (
                  <p className="flex items-center gap-2">
                    <ThinkingSpinner />
                    <span>{m.content}</span>
                  </p>
                ) : (
                  <p className="whitespace-pre-wrap">{m.welcome ? t("copilot.welcome") : m.content}</p>
                )}
                {m.sources && m.sources.length > 0 && (
                  <ul className="mt-2 space-y-1 border-t border-slate-200 pt-2 text-xs text-slate-600">
                    {m.sources.map((s, idx) => (
                      // Chats saved before citations had numbers carry no `ref`.
                      <li key={s.ref ?? idx}>
                        {s.ref != null && <span className="font-mono text-slate-500">[{s.ref}] </span>}
                        <strong>{s.title}</strong>
                        {s.heading ? ` — ${s.heading}` : ""}: {s.excerpt}
                      </li>
                    ))}
                  </ul>
                )}
                {m.answerLanguage && m.answerLanguage !== lang && (
                  // The answer followed the question's language; offer, never force, a UI switch (ADR 0005).
                  <p className="mt-2 border-t border-slate-200 pt-2 text-xs text-slate-600">
                    {t(`copilot.answeredIn.${m.answerLanguage}`)}{" "}
                    <button
                      type="button"
                      onClick={() => setLang(m.answerLanguage!)}
                      className="font-medium text-accent underline"
                    >
                      {t(`copilot.switchTo.${m.answerLanguage}`)}
                    </button>
                  </p>
                )}
              </div>
            ))}
            <div ref={bottomRef} />
          </div>

          <I18nForm onSubmit={onSubmit} className="flex gap-2 border-t border-slate-100 p-3">
            <input
              className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none focus:border-accent disabled:bg-slate-50"
              placeholder={busy ? t("copilot.thinking") : t("copilot.placeholder")}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={busy}
            />
            <button
              type="submit"
              disabled={busy}
              className="inline-flex min-w-[5.5rem] items-center justify-center gap-2 rounded-xl bg-ink px-4 py-2 text-sm font-medium text-white disabled:cursor-wait disabled:opacity-80"
            >
              {busy ? <ThinkingSpinner light /> : t("copilot.send")}
            </button>
          </I18nForm>
        </>
      )}
    </aside>
  );
}
