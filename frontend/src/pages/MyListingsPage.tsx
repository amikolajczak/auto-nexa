import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import * as api from "../api/client";
import { useI18n } from "../i18n";
import { useAuth } from "../state/auth";

export default function MyListingsPage() {
  const { t, locale } = useI18n();
  const { token } = useAuth();
  const navigate = useNavigate();
  const [items, setItems] = useState<api.Listing[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = useCallback(async () => {
    if (!token) return;
    try {
      const res = await api.fetchMyListings(token);
      setItems(res.items);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [token]);

  useEffect(() => {
    if (!token) {
      navigate("/login?next=/my-listings", { replace: true });
      return;
    }
    let cancelled = false;
    api.fetchMyListings(token).then(
      (res) => {
        if (cancelled) return;
        setItems(res.items);
        setError(null);
      },
      (e) => !cancelled && setError(e instanceof Error ? e.message : String(e)),
    );
    return () => {
      cancelled = true;
    };
  }, [token, navigate]);

  async function closeListing(id: number) {
    if (!token) return;
    if (!confirm(t("my.confirmClose"))) return;
    setBusyId(id);
    try {
      await api.updateListing(token, id, { status: "closed" });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusyId(null);
    }
  }

  async function restoreListing(id: number) {
    if (!token) return;
    if (!confirm(t("my.confirmRestore"))) return;
    setBusyId(id);
    try {
      await api.updateListing(token, id, { status: "active" });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusyId(null);
    }
  }

  async function removeListing(id: number) {
    if (!token) return;
    if (!confirm(t("my.confirmDelete"))) return;
    setBusyId(id);
    try {
      await api.deleteListing(token, id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusyId(null);
    }
  }

  if (!token) {
    return <p className="text-sm text-slate-600">{t("my.redirectLogin")}</p>;
  }

  return (
    <div className="space-y-4 pb-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-bold tracking-tight">{t("my.title")}</h1>
          <p className="text-slate-600">{t("my.count", { count: items.length })}</p>
        </div>
        <Link to="/sell" className="rounded-xl bg-accent px-4 py-2 text-sm font-medium text-white">
          {t("my.create")}
        </Link>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center">
          <p className="font-medium text-slate-800">{t("my.empty")}</p>
          <p className="mt-1 text-sm text-slate-600">{t("my.emptyHint")}</p>
          <Link to="/sell" className="mt-4 inline-block text-sm font-medium text-accent hover:underline">
            {t("my.goSell")}
          </Link>
        </div>
      ) : (
        <ul className="space-y-3">
          {items.map((item) => {
            const img = item.images.find((i) => i.is_primary) || item.images[0];
            const closed = item.status !== "active";
            return (
              <li
                key={item.id}
                className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-3 sm:flex-row sm:items-center"
              >
                <div className="h-24 w-full shrink-0 overflow-hidden rounded-xl bg-slate-100 sm:w-36">
                  {img ? (
                    <img src={img.url} alt="" className="h-full w-full object-cover" />
                  ) : (
                    <div className="flex h-full items-center justify-center text-xs text-slate-400">
                      {t("common.noPhoto")}
                    </div>
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-display font-semibold">{item.title}</h2>
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs ${
                        closed ? "bg-slate-100 text-slate-600" : "bg-emerald-50 text-emerald-700"
                      }`}
                    >
                      {closed ? t("my.closed") : t("my.active")}
                    </span>
                  </div>
                  <p className="text-sm text-slate-600">
                    {item.year} · {Number(item.price).toLocaleString(locale)} {t("common.currency")} · {item.city}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Link
                    to={`/listings/${item.id}`}
                    className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm hover:bg-slate-50"
                  >
                    {t("my.preview")}
                  </Link>
                  <Link
                    to={`/my-listings/${item.id}/edit`}
                    className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm hover:bg-slate-50"
                  >
                    {t("my.edit")}
                  </Link>
                  {closed ? (
                    <button
                      type="button"
                      disabled={busyId === item.id}
                      onClick={() => restoreListing(item.id)}
                      className="rounded-lg border border-emerald-200 px-3 py-1.5 text-sm text-emerald-800 hover:bg-emerald-50 disabled:opacity-50"
                    >
                      {t("my.restore")}
                    </button>
                  ) : (
                    <button
                      type="button"
                      disabled={busyId === item.id}
                      onClick={() => closeListing(item.id)}
                      className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm hover:bg-slate-50 disabled:opacity-50"
                    >
                      {t("my.close")}
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={busyId === item.id}
                    onClick={() => removeListing(item.id)}
                    className="rounded-lg border border-red-200 px-3 py-1.5 text-sm text-red-700 hover:bg-red-50 disabled:opacity-50"
                  >
                    {t("my.delete")}
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
