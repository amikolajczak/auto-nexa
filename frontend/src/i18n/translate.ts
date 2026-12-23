import en from "./en";
import pl from "./pl";
import type { Dict, Lang } from "./types";

const DICTS: Record<Lang, Dict> = { pl, en };

type Vars = Record<string, string | number>;

function interpolate(template: string, vars?: Vars): string {
  if (!vars) return template;
  return template.replace(/\{\{(\w+)\}\}/g, (_, key: string) =>
    vars[key] !== undefined && vars[key] !== null ? String(vars[key]) : `{{${key}}}`,
  );
}

/** The text for `key` in `lang`; Polish, then `fallback`, then the key itself when it is missing. */
export function translate(lang: Lang, key: string, vars?: Vars, fallback?: string): string {
  return interpolate(DICTS[lang][key] ?? DICTS.pl[key] ?? fallback ?? key, vars);
}

/** The UI language outside React: the provider keeps it on `<html lang>`. */
export function currentLang(): Lang {
  return typeof document !== "undefined" && document.documentElement.lang === "en" ? "en" : "pl";
}
