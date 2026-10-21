import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import en from "./en";
import pl from "./pl";
import type { Dict, Lang, TFunction } from "./types";

const STORAGE_KEY = "ac_lang";
const DICTS: Record<Lang, Dict> = { pl, en };

type I18nContextValue = {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: TFunction;
  locale: string;
};

const I18nContext = createContext<I18nContextValue | null>(null);

function loadLang(): Lang {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw === "en" || raw === "pl") return raw;
  } catch {
    /* ignore */
  }
  return "pl";
}

function interpolate(template: string, vars?: Record<string, string | number>): string {
  if (!vars) return template;
  return template.replace(/\{\{(\w+)\}\}/g, (_, key: string) =>
    vars[key] !== undefined && vars[key] !== null ? String(vars[key]) : `{{${key}}}`,
  );
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => {
    const initial = loadLang();
    if (typeof document !== "undefined") document.documentElement.lang = initial;
    return initial;
  });

  const setLang = useCallback((next: Lang) => {
    setLangState(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      /* ignore */
    }
    document.documentElement.lang = next;
  }, []);

  const t = useCallback<TFunction>(
    (key, vars, fallback) => {
      const dict = DICTS[lang];
      const raw = dict[key] ?? DICTS.pl[key] ?? fallback ?? key;
      return interpolate(raw, vars);
    },
    [lang],
  );

  const value = useMemo(
    () => ({
      lang,
      setLang,
      t,
      locale: lang === "pl" ? "pl-PL" : "en-GB",
    }),
    [lang, setLang, t],
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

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
