import React, { useCallback, useEffect, useMemo, useState } from "react";
import type { ListingDraft, SearchFilters } from "../api/client";
import { useI18n } from "../i18n";
import { CopilotContext, isWelcomeMessage, type ChatMsg } from "./copilot";

const emptyDraft: ListingDraft = {
  title: "",
  make: "",
  model: "",
  generation: "",
  year: undefined,
  mileage: undefined,
  fuel: "",
  engine_capacity_cc: undefined,
  engine_power_hp: undefined,
  transmission: "",
  drivetrain: "",
  body_type: "",
  price: undefined,
  vin: "",
  plate_number: "",
  first_registration_date: null,
  first_registration_country: null,
  current_registration_country: null,
  vehicle_condition: null,
  damage_status: null,
  steering: null,
  seller_type: null,
  offer_type: null,
  city: null,
  voivodeship: null,
  description: null,
  color: null,
  seats: null,
  doors: null,
  equipment: [],
};

function loadJson<T>(key: string, fallback: T): T {
  try {
    const raw = sessionStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

export function CopilotProvider({ children }: { children: React.ReactNode }) {
  const { t, lang } = useI18n();
  const [messages, setMessages] = useState<ChatMsg[]>(() =>
    loadJson("ac_copilot_messages", [{ role: "assistant", content: "" }]),
  );
  const [draft, setDraft] = useState<ListingDraft>(() => loadJson("ac_copilot_draft", emptyDraft));
  const [filters, setFilters] = useState<SearchFilters>(() => loadJson("ac_copilot_filters", {}));
  const [chatEpoch, setChatEpoch] = useState(0);
  const [threadId, setThreadIdState] = useState<string | null>(() => loadJson("ac_copilot_thread", null));

  const persist = useCallback((key: string, value: unknown) => {
    try {
      sessionStorage.setItem(key, JSON.stringify(value));
    } catch {
      /* ignore quota */
    }
  }, []);

  const welcomeMessage = useCallback((): ChatMsg => {
    return { role: "assistant", content: t("copilot.welcome") };
  }, [t]);

  const setThreadId = useCallback(
    (id: string | null) => {
      setThreadIdState(id);
      persist("ac_copilot_thread", id);
    },
    [persist],
  );

  const resetChat = useCallback(() => {
    const next = [welcomeMessage()];
    setMessages(next);
    persist("ac_copilot_messages", next);
    setThreadId(null);
    setChatEpoch((n) => n + 1);
  }, [persist, welcomeMessage, setThreadId]);

  // Keep welcome bubble in sync with UI language
  useEffect(() => {
    const welcome = t("copilot.welcome");
    setMessages((prev) => {
      if (prev.length === 0) {
        const next = [{ role: "assistant" as const, content: welcome }];
        persist("ac_copilot_messages", next);
        return next;
      }
      if (
        prev.length === 1 &&
        prev[0].role === "assistant" &&
        (isWelcomeMessage(prev[0].content) || !prev[0].content)
      ) {
        const next = [{ role: "assistant" as const, content: welcome }];
        persist("ac_copilot_messages", next);
        return next;
      }
      if (prev[0]?.role === "assistant" && isWelcomeMessage(prev[0].content)) {
        const next = [{ ...prev[0], content: welcome }, ...prev.slice(1)];
        persist("ac_copilot_messages", next);
        return next;
      }
      return prev;
    });
  }, [lang, t, persist]);

  const mergeDraft = useCallback(
    (partial: ListingDraft) => {
      setDraft((prev) => {
        const next = { ...prev };
        for (const [k, v] of Object.entries(partial)) {
          if (v !== undefined && v !== null && v !== "") {
            (next as Record<string, unknown>)[k] = v;
          }
        }
        persist("ac_copilot_draft", next);
        return next;
      });
    },
    [persist],
  );

  const applyBuyFilters = useCallback(
    (partial: SearchFilters) => {
      setFilters((prev) => {
        const next = { ...prev, ...partial };
        persist("ac_copilot_filters", next);
        return next;
      });
    },
    [persist],
  );

  const wrappedSetMessages: typeof setMessages = useCallback(
    (updater) => {
      setMessages((prev) => {
        const next = typeof updater === "function" ? updater(prev) : updater;
        persist("ac_copilot_messages", next);
        return next;
      });
    },
    [persist],
  );

  const wrappedSetFilters: typeof setFilters = useCallback(
    (updater) => {
      setFilters((prev) => {
        const next = typeof updater === "function" ? updater(prev) : updater;
        persist("ac_copilot_filters", next);
        return next;
      });
    },
    [persist],
  );

  const wrappedSetDraft: typeof setDraft = useCallback(
    (updater) => {
      setDraft((prev) => {
        const next = typeof updater === "function" ? updater(prev) : updater;
        persist("ac_copilot_draft", next);
        return next;
      });
    },
    [persist],
  );

  const value = useMemo(
    () => ({
      messages,
      setMessages: wrappedSetMessages,
      draft,
      mergeDraft,
      setDraft: wrappedSetDraft,
      filters,
      setFilters: wrappedSetFilters,
      applyBuyFilters,
      threadId,
      setThreadId,
      resetChat,
      chatEpoch,
    }),
    [
      threadId,
      setThreadId,
      messages,
      wrappedSetMessages,
      draft,
      mergeDraft,
      wrappedSetDraft,
      filters,
      wrappedSetFilters,
      applyBuyFilters,
      resetChat,
      chatEpoch,
    ],
  );

  return <CopilotContext.Provider value={value}>{children}</CopilotContext.Provider>;
}
