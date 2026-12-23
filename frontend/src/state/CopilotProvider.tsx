import React, { useCallback, useMemo, useState } from "react";
import type { ListingDraft, SearchFilters } from "../api/client";
import { CopilotContext, type ChatMsg } from "./copilot";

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

/** The greeting row; its text is translated when rendered, so it follows the UI language. */
const WELCOME: ChatMsg = { role: "assistant", content: "", welcome: true };

// Chats saved before the welcome flag stored the greeting as text in either language.
const LEGACY_WELCOME_PREFIXES = ["Opisz auto do sprzedaży", "Describe a car to sell"];

/** Saved messages with the greeting first, as a flagged row. */
function withWelcome(saved: ChatMsg[]): ChatMsg[] {
  const [first, ...rest] = saved;
  const isGreeting =
    first?.role === "assistant" &&
    (first.welcome || !first.content || LEGACY_WELCOME_PREFIXES.some((p) => first.content.startsWith(p)));
  return isGreeting ? [WELCOME, ...rest] : [WELCOME, ...saved];
}

export function CopilotProvider({ children }: { children: React.ReactNode }) {
  const [messages, setMessages] = useState<ChatMsg[]>(() =>
    withWelcome(loadJson<ChatMsg[]>("ac_copilot_messages", [])),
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

  const setThreadId = useCallback(
    (id: string | null) => {
      setThreadIdState(id);
      persist("ac_copilot_thread", id);
    },
    [persist],
  );

  const resetChat = useCallback(() => {
    const next = [WELCOME];
    setMessages(next);
    persist("ac_copilot_messages", next);
    setThreadId(null);
    setChatEpoch((n) => n + 1);
  }, [persist, setThreadId]);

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
