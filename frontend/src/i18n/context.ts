import { createContext, useCallback, useContext } from "react";
import type { Lang, TFunction } from "./types";

export type I18nContextValue = {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: TFunction;
  locale: string;
};

export const I18nContext = createContext<I18nContextValue | null>(null);

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used within I18nProvider");
  return ctx;
}

/** Translate a catalog enum value; falls back to API label / raw value. */
export function useCatalogLabel() {
  const { t } = useI18n();
  return useCallback(
    (kind: string, value: string | null | undefined, fallback?: string) => {
      if (!value) return fallback ?? "";
      return t(`catalog.${kind}.${value}`, undefined, fallback ?? value);
    },
    [t],
  );
}
