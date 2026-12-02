import { FormEvent, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import * as api from "../api/client";
import EquipmentPicker from "../components/EquipmentPicker";
import FilePicker from "../components/FilePicker";
import I18nForm from "../components/I18nForm";
import { useCatalogLabel, useI18n } from "../i18n";
import { useAuth } from "../state/auth";

const inputClass = "w-full rounded-xl border border-slate-200 px-3 py-2";
const MAX_IMAGES = 5;

export default function EditListingPage() {
  const { t, locale } = useI18n();
  const cat = useCatalogLabel();
  const { id } = useParams();
  const { token } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState<api.Listing | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [options, setOptions] = useState<api.CatalogOptions | null>(null);

  async function reloadListing() {
    if (!id) return;
    const listing = await api.fetchListing(Number(id));
    setForm(listing);
  }

  useEffect(() => {
    if (!token) {
      navigate(`/login?next=/my-listings/${id}/edit`, { replace: true });
      return;
    }
    if (!id) return;
    (async () => {
      try {
        const [listing, opt] = await Promise.all([api.fetchListing(Number(id)), api.fetchCatalogOptions()]);
        setForm(listing);
        setOptions(opt);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    })();
  }, [token, id, navigate]);

  function patch<K extends keyof api.Listing>(key: K, value: api.Listing[K]) {
    setForm((f) => (f ? { ...f, [key]: value } : f));
  }

  async function removeImage(imageId: number) {
    if (!token || !id || !form) return;
    if (form.images.length <= 1) {
      setError(t("edit.minOnePhoto"));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const updated = await api.deleteListingImage(token, Number(id), imageId);
      setForm(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function onAddFiles(fileList: FileList | null) {
    if (!token || !id || !form || !fileList?.length) return;
    const room = MAX_IMAGES - form.images.length;
    if (room <= 0) {
      setError(t("edit.maxPhotos", { max: MAX_IMAGES }));
      return;
    }
    const toUpload = Array.from(fileList).slice(0, room);
    setBusy(true);
    setError(null);
    try {
      let updated: api.Listing | null = null;
      for (const file of toUpload) {
        updated = await api.uploadListingImage(token, Number(id), file);
      }
      if (updated) setForm(updated);
      else await reloadListing();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!token || !form || !id) return;
    setBusy(true);
    setError(null);
    try {
      await api.updateListing(token, Number(id), {
        title: form.title,
        price: Number(form.price),
        mileage: Number(form.mileage),
        fuel: form.fuel,
        description: form.description,
        city: form.city,
        voivodeship: form.voivodeship,
        seller_type: form.seller_type,
        offer_type: form.offer_type,
        vehicle_condition: form.vehicle_condition,
        damage_status: form.damage_status,
        color: form.color,
        plate_number: form.plate_number || null,
        equipment: form.equipment ?? [],
      });
      navigate("/my-listings");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  if (!token) return <p className="text-sm text-slate-600">{t("common.redirecting")}</p>;
  if (!form) return <p className="text-sm text-slate-600">{error || t("common.loading")}</p>;

  const slotsLeft = MAX_IMAGES - form.images.length;

  return (
    <div className="mx-auto max-w-xl space-y-4 pb-8">
      <Link to="/my-listings" className="text-sm text-accent">
        {t("edit.back")}
      </Link>
      <I18nForm onSubmit={onSubmit} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <h1 className="font-display text-2xl font-bold">{t("edit.title")}</h1>
        <p className="text-sm text-slate-600">
          {form.make} {form.model}
          {form.generation && ` · ${form.generation}`}
        </p>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-600">{t("edit.titleField")}</span>
          <input
            className={inputClass}
            value={form.title ?? ""}
            required
            onChange={(e) => patch("title", e.target.value)}
          />
        </label>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">{t("edit.price")}</span>
            <input
              type="number"
              className={inputClass}
              value={form.price ?? ""}
              required
              onChange={(e) => patch("price", e.target.value as unknown as number)}
            />
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">{t("edit.mileage")}</span>
            <input
              type="number"
              className={inputClass}
              value={form.mileage ?? ""}
              required
              onChange={(e) => patch("mileage", Number(e.target.value))}
            />
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">{t("edit.fuel")}</span>
            <select
              className={inputClass}
              value={form.fuel ?? ""}
              required
              onChange={(e) => patch("fuel", e.target.value)}
            >
              {options?.fuels.map((o) => (
                <option key={o.value} value={o.value}>
                  {cat("fuel", o.value, o.label)}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">{t("edit.plate")}</span>
            <input
              className={inputClass}
              value={form.plate_number ?? ""}
              required
              onChange={(e) => patch("plate_number", e.target.value)}
            />
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">{t("edit.city")}</span>
            <input
              className={inputClass}
              value={form.city ?? ""}
              required
              onChange={(e) => patch("city", e.target.value)}
            />
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">{t("edit.voivodeship")}</span>
            <select
              className={inputClass}
              value={form.voivodeship ?? ""}
              required
              onChange={(e) => patch("voivodeship", e.target.value)}
            >
              {options?.voivodeships.map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">{t("edit.sellerType")}</span>
            <select
              className={inputClass}
              value={form.seller_type ?? ""}
              required
              onChange={(e) => patch("seller_type", e.target.value)}
            >
              {options?.seller_types.map((o) => (
                <option key={o.value} value={o.value}>
                  {cat("seller", o.value, o.label)}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">{t("edit.offerType")}</span>
            <select
              className={inputClass}
              value={form.offer_type ?? ""}
              required
              onChange={(e) => patch("offer_type", e.target.value)}
            >
              {options?.offer_types.map((o) => (
                <option key={o.value} value={o.value}>
                  {cat("offer", o.value, o.label)}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">{t("edit.condition")}</span>
            <select
              className={inputClass}
              value={form.vehicle_condition ?? ""}
              required
              onChange={(e) => patch("vehicle_condition", e.target.value)}
            >
              {options?.vehicle_conditions.map((o) => (
                <option key={o.value} value={o.value}>
                  {cat("condition", o.value, o.label)}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">{t("edit.damage")}</span>
            <select
              className={inputClass}
              value={form.damage_status ?? ""}
              required
              onChange={(e) => patch("damage_status", e.target.value)}
            >
              {options?.damage_statuses.map((o) => (
                <option key={o.value} value={o.value}>
                  {cat("damage", o.value, o.label)}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-600">{t("edit.color")}</span>
          <select
            className={inputClass}
            value={form.color ?? ""}
            onChange={(e) => patch("color", e.target.value || null)}
          >
            <option value="">{t("common.choose")}</option>
            {form.color && !options?.colors?.some((o) => o.value === form.color) && (
              <option value={form.color}>{cat("color", form.color, form.color)}</option>
            )}
            {options?.colors?.map((o) => (
              <option key={o.value} value={o.value}>
                {cat("color", o.value, o.label)}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-600">{t("edit.description")}</span>
          <textarea
            className={inputClass}
            rows={4}
            required
            value={form.description ?? ""}
            onChange={(e) => patch("description", e.target.value)}
          />
        </label>
        <div className="space-y-1 text-sm">
          <span className="mb-1 block text-slate-600">{t("edit.equipment")}</span>
          <EquipmentPicker
            categories={options?.equipment_categories ?? []}
            value={form.equipment ?? []}
            onChange={(next) => patch("equipment", next)}
            placeholder={t("edit.equipment")}
          />
        </div>

        <section className="space-y-2 border-t border-slate-100 pt-3">
          <h2 className="font-display text-lg font-semibold">{t("edit.photos")}</h2>
          <p className="text-xs text-slate-500">
            {t("edit.photosHint", {
              max: MAX_IMAGES,
              slots: slotsLeft.toLocaleString(locale),
            })}
          </p>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            {form.images.map((img) => (
              <div key={img.id} className="relative overflow-hidden rounded-xl border border-slate-200">
                <img src={img.url} alt="" className="aspect-[4/3] w-full object-cover" />
                {img.is_primary && (
                  <span className="absolute left-2 top-2 rounded bg-ink/80 px-1.5 py-0.5 text-[10px] text-white">
                    {t("edit.primary")}
                  </span>
                )}
                <button
                  type="button"
                  aria-label={t("edit.removePhoto")}
                  disabled={busy || form.images.length <= 1}
                  onClick={() => removeImage(img.id)}
                  className="absolute right-1.5 top-1.5 flex h-7 w-7 items-center justify-center rounded-full bg-ink/80 text-sm font-bold text-white hover:bg-red-600 disabled:opacity-40"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
          {slotsLeft > 0 && (
            <div className="block text-sm">
              <span className="mb-1 block text-slate-600">
                {t("edit.addPhotos", { n: slotsLeft.toLocaleString(locale) })}
              </span>
              <FilePicker
                key={`add-${form.images.length}`}
                multiple
                disabled={busy}
                onChange={(list) => {
                  void onAddFiles(list);
                }}
              />
            </div>
          )}
        </section>

        {error && <p className="text-sm text-red-600">{error}</p>}
        <button
          type="submit"
          disabled={busy}
          className="rounded-xl bg-accent px-4 py-2 font-medium text-white disabled:opacity-50"
        >
          {t("common.save")}
        </button>
      </I18nForm>
    </div>
  );
}
