export type Lang = "pl" | "en";

export type Dict = Record<string, string>;

export type TFunction = (key: string, vars?: Record<string, string | number>, fallback?: string) => string;
