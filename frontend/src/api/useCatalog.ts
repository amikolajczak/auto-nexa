import { useEffect, useState } from "react";
import * as api from "./client";

type Loaded = { key: string; items: string[] };

/**
 * Items fetched for `key`, or [] while none are loaded for it (no key, still loading,
 * or the request failed). Keying the result means a stale list for a previous key is
 * never shown and nothing has to be reset when the key goes away.
 */
function useKeyedItems(key: string | null, load: () => Promise<{ items: string[] }>): string[] {
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  useEffect(() => {
    if (key === null) return;
    let cancelled = false;
    load().then(
      (res) => !cancelled && setLoaded({ key, items: res.items }),
      () => !cancelled && setLoaded({ key, items: [] }),
    );
    return () => {
      cancelled = true;
    };
    // `load` is a fresh closure every render; `key` identifies what it fetches.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return key !== null && loaded?.key === key ? loaded.items : [];
}

/** Models of a make from the catalog; [] without a make. */
export function useModels(make: string | null | undefined): string[] {
  return useKeyedItems(make || null, () => api.fetchModels(make!));
}

/** Generations of a make and model from the catalog; [] until both are chosen. */
export function useGenerations(make: string | null | undefined, model: string | null | undefined): string[] {
  return useKeyedItems(make && model ? JSON.stringify([make, model]) : null, () => api.fetchGenerations(make!, model!));
}
