import { useCallback, useMemo, useState, type ReactNode } from "react";
import { I18nContext } from "./context";
import { translate } from "./translate";
import type { Lang, TFunction } from "./types";

const STORAGE_KEY = "ac_lang";

function loadLang(): Lang {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw === "en" || raw === "pl") return raw;
  } catch {
    /* ignore */
  }
  return "pl";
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

  const t = useCallback<TFunction>((key, vars, fallback) => translate(lang, key, vars, fallback), [lang]);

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
