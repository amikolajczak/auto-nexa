import { createContext, useContext, type Dispatch, type SetStateAction } from "react";
import type { ListingDraft, SearchFilters, SourceRef } from "../api/client";
import type { Lang } from "../i18n";

export type ChatMsg = {
  role: "user" | "assistant";
  content: string;
  /** Temporary row while a turn runs: a “thinking” label, then the answer as it streams. */
  pending?: boolean;
  /** The pending row already shows streamed answer text rather than the thinking label. */
  streaming?: boolean;
  sources?: SourceRef[];
  /** Language the answer was given in, when it follows the question rather than the UI. */
  answerLanguage?: Lang;
};

export type CopilotCtx = {
  messages: ChatMsg[];
  setMessages: Dispatch<SetStateAction<ChatMsg[]>>;
  draft: ListingDraft;
  mergeDraft: (partial: ListingDraft) => void;
  setDraft: Dispatch<SetStateAction<ListingDraft>>;
  filters: SearchFilters;
  setFilters: Dispatch<SetStateAction<SearchFilters>>;
  applyBuyFilters: (partial: SearchFilters) => void;
  /** Server-side conversation to continue; null starts a new one (see ADR 0010). */
  threadId: string | null;
  setThreadId: (id: string | null) => void;
  /** Reset chat UI and drop the thread id so the next turn starts a new conversation. */
  resetChat: () => void;
  /** Bumps on each reset — ignore in-flight responses from an older session. */
  chatEpoch: number;
};

export const CopilotContext = createContext<CopilotCtx | null>(null);

const WELCOME_MARKERS = ["Opisz auto do sprzedaży", "Describe a car to sell"];

export function isWelcomeMessage(content: string): boolean {
  return WELCOME_MARKERS.some((m) => content.startsWith(m));
}

export function useCopilot() {
  const ctx = useContext(CopilotContext);
  if (!ctx) throw new Error("CopilotProvider missing");
  return ctx;
}
