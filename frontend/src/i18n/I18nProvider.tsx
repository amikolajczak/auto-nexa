import { useCallback, useMemo, useState, type ReactNode } from "react";
import { I18nContext } from "./context";
import en from "./en";
import pl from "./pl";
import type { Dict, Lang, TFunction } from "./types";

const STORAGE_KEY = "ac_lang";
const DICTS: Record<Lang, Dict> = { pl, en };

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
