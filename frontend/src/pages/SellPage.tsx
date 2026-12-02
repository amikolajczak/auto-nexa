import { FormEvent, type ReactNode, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import * as api from "../api/client";
import EquipmentPicker from "../components/EquipmentPicker";
import FilePicker from "../components/FilePicker";
import I18nForm from "../components/I18nForm";
import { useCatalogLabel, useI18n } from "../i18n";
import { useAuth } from "../state/auth";
import { useCopilot } from "../state/copilot";

function FieldLabel({ children }: { children: ReactNode }) {
  return <span className="mb-1 block text-slate-600">{children}</span>;
}

const inputClass = "w-full rounded-xl border border-slate-200 px-3 py-2";

/** Optional int in [min, max]; invalid / empty → null (never send negatives to the API). */
function optionalBoundedInt(value: unknown, min: number, max: number): number | null {
  if (value === undefined || value === null || value === "") return null;
  const n = typeof value === "number" ? value : Number(String(value).trim());
  if (!Number.isFinite(n)) return null;
  const i = Math.trunc(n);
  if (i < min || i > max) return null;
  return i;
}

export default function SellPage() {
  const { t } = useI18n();
  const cat = useCatalogLabel();
  const { token } = useAuth();
  const navigate = useNavigate();
  const { draft, setDraft } = useCopilot();
  const [files, setFiles] = useState<FileList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [makes, setMakes] = useState<string[]>([]);
  const [models, setModels] = useState<string[]>([]);
  const [generations, setGenerations] = useState<string[]>([]);
  const [options, setOptions] = useState<api.CatalogOptions | null>(null);

  useEffect(() => {
    if (!token) navigate("/login?next=/sell", { replace: true });
  }, [token, navigate]);

  useEffect(() => {
    (async () => {
      try {
        const [m, opt] = await Promise.all([api.fetchMakes(), api.fetchCatalogOptions()]);
        setMakes(m.items);
        setOptions(opt);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    })();
  }, []);

  useEffect(() => {
    if (!draft.make) {
      setModels([]);
      setGenerations([]);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const res = await api.fetchModels(draft.make!);
        if (!cancelled) setModels(res.items);
      } catch {
        if (!cancelled) setModels([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [draft.make]);

  useEffect(() => {
    if (!draft.make || !draft.model) {
      setGenerations([]);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const res = await api.fetchGenerations(draft.make!, draft.model!);
        if (!cancelled) setGenerations(res.items);
      } catch {
        if (!cancelled) setGenerations([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [draft.make, draft.model]);

  const equipment = useMemo(() => draft.equipment ?? [], [draft.equipment]);

  function patch<K extends keyof api.ListingDraft>(key: K, value: api.ListingDraft[K]) {
    setDraft((d) => ({ ...d, [key]: value }));
  }

  // Conditional requirements mirror the API rules: no displacement for electric cars,
  // registration details only for used cars.
  const isElectric = draft.fuel === "electric";
  const isUsed = draft.vehicle_condition !== "new";

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!token) {
      navigate("/login?next=/sell");
      return;
    }
    if (!files || files.length < 1) {
      setError(t("sell.needPhoto"));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const listing = await api.createListing(token, {
        title: draft.title || `${draft.make} ${draft.model} ${draft.year}`,
        make: draft.make,
        model: draft.model,
        generation: draft.generation || null,
        year: Number(draft.year),
        mileage: Number(draft.mileage),
        fuel: draft.fuel,
        // Electric vehicles have no displacement: send null, never 0 (ADR 0008).
        engine_capacity_cc: isElectric || draft.engine_capacity_cc === "" ? null : Number(draft.engine_capacity_cc),
        engine_power_hp: Number(draft.engine_power_hp),
        transmission: draft.transmission,
        drivetrain: draft.drivetrain,
        body_type: draft.body_type,
        price: Number(draft.price),
        vin: draft.vin,
        plate_number: draft.plate_number || null,
        first_registration_date: draft.first_registration_date || null,
        first_registration_country: draft.first_registration_country || null,
        current_registration_country: draft.current_registration_country || null,
        vehicle_condition: draft.vehicle_condition,
        damage_status: draft.damage_status,
        steering: draft.steering,
        seller_type: draft.seller_type,
        offer_type: draft.offer_type,
        city: draft.city,
        voivodeship: draft.voivodeship,
        description: draft.description,
        color: draft.color || null,
        seats: optionalBoundedInt(draft.seats, 1, 20),
        doors: optionalBoundedInt(draft.doors, 1, 10),
        equipment: equipment,
      });
      for (const file of Array.from(files).slice(0, 5)) {
        await api.uploadListingImage(token, listing.id, file);
      }
      navigate(`/listings/${listing.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  if (!token) {
    return <p className="text-sm text-slate-600">{t("my.redirectLogin")}</p>;
  }

  return (
    <div className="relative pb-8">
      <I18nForm
        onSubmit={onSubmit}
        className="max-w-2xl space-y-6 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
      >
        <div>
          <h1 className="font-display text-2xl font-bold">{t("sell.title")}</h1>
        </div>

        <section className="space-y-3">
          <h2 className="font-display text-lg font-semibold">{t("sell.section.basic")}</h2>
          <label className="block text-sm">
            <FieldLabel>{t("sell.titleField")}</FieldLabel>
            <input
              className={inputClass}
              value={draft.title ?? ""}
              onChange={(e) => patch("title", e.target.value)}
              required
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="block text-sm">
              <FieldLabel>{t("sell.make")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.make ?? ""}
                required
                onChange={(e) => setDraft((d) => ({ ...d, make: e.target.value, model: "", generation: "" }))}
              >
                <option value="">{t("common.choose")}</option>
                {makes.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.model")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.model ?? ""}
                required
                disabled={!draft.make}
                onChange={(e) => setDraft((d) => ({ ...d, model: e.target.value, generation: "" }))}
              >
                <option value="">{t("common.choose")}</option>
                {models.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.generation")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.generation ?? ""}
                required
                disabled={!draft.model}
                onChange={(e) => patch("generation", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {generations.map((g) => (
                  <option key={g} value={g}>
                    {g}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-sm">
              <FieldLabel>{t("sell.year")}</FieldLabel>
              <input
                type="number"
                className={inputClass}
                value={draft.year ?? ""}
                required
                onChange={(e) => patch("year", e.target.value)}
              />
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.body")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.body_type ?? ""}
                required
                onChange={(e) => patch("body_type", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.body_types.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("body", o.value, o.label)}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="font-display text-lg font-semibold">{t("sell.section.engine")}</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-sm">
              <FieldLabel>{t("sell.capacity")}</FieldLabel>
              <input
                type="number"
                className={inputClass}
                value={isElectric ? "" : (draft.engine_capacity_cc ?? "")}
                required={!isElectric}
                disabled={isElectric}
                onChange={(e) => patch("engine_capacity_cc", e.target.value)}
              />
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.power")}</FieldLabel>
              <input
                type="number"
                className={inputClass}
                value={draft.engine_power_hp ?? ""}
                required
                onChange={(e) => patch("engine_power_hp", e.target.value)}
              />
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.fuel")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.fuel ?? ""}
                required
                onChange={(e) => patch("fuel", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.fuels.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("fuel", o.value, o.label)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.transmission")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.transmission ?? ""}
                required
                onChange={(e) => patch("transmission", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.transmissions.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("transmission", o.value, o.label)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.drivetrain")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.drivetrain ?? ""}
                required
                onChange={(e) => patch("drivetrain", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.drivetrains.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("drivetrain", o.value, o.label)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.mileage")}</FieldLabel>
              <input
                type="number"
                className={inputClass}
                value={draft.mileage ?? ""}
                required
                onChange={(e) => patch("mileage", e.target.value)}
              />
            </label>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="font-display text-lg font-semibold">{t("sell.section.reg")}</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-sm">
              <FieldLabel>{t("sell.vin")}</FieldLabel>
              <input
                className={inputClass}
                value={draft.vin ?? ""}
                required
                onChange={(e) => patch("vin", e.target.value)}
              />
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.plate")}</FieldLabel>
              <input
                className={inputClass}
                value={draft.plate_number ?? ""}
                onChange={(e) => patch("plate_number", e.target.value)}
              />
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.firstRegDate")}</FieldLabel>
              <input
                type="date"
                className={inputClass}
                value={draft.first_registration_date ?? ""}
                required={isUsed}
                onChange={(e) => patch("first_registration_date", e.target.value)}
              />
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.firstRegCountry")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.first_registration_country ?? ""}
                required={isUsed}
                onChange={(e) => patch("first_registration_country", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.countries.map((c) => (
                  <option key={c} value={c}>
                    {cat("country", c, c)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm sm:col-span-2">
              <FieldLabel>{t("sell.currentRegCountry")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.current_registration_country ?? ""}
                required={isUsed}
                onChange={(e) => patch("current_registration_country", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.countries.map((c) => (
                  <option key={c} value={c}>
                    {cat("country", c, c)}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="font-display text-lg font-semibold">{t("sell.section.condition")}</h2>
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="block text-sm">
              <FieldLabel>{t("sell.condition")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.vehicle_condition ?? ""}
                required
                onChange={(e) => patch("vehicle_condition", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.vehicle_conditions.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("condition", o.value, o.label)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.damage")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.damage_status ?? ""}
                required
                onChange={(e) => patch("damage_status", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.damage_statuses.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("damage", o.value, o.label)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.steering")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.steering ?? ""}
                required
                onChange={(e) => patch("steering", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.steerings.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("steering", o.value, o.label)}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="font-display text-lg font-semibold">{t("sell.section.seller")}</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-sm">
              <FieldLabel>{t("sell.price")}</FieldLabel>
              <input
                type="number"
                className={inputClass}
                value={draft.price ?? ""}
                required
                onChange={(e) => patch("price", e.target.value)}
              />
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.offerType")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.offer_type ?? ""}
                required
                onChange={(e) => patch("offer_type", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.offer_types.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("offer", o.value, o.label)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.sellerType")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.seller_type ?? ""}
                required
                onChange={(e) => patch("seller_type", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.seller_types.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("seller", o.value, o.label)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.city")}</FieldLabel>
              <input
                className={inputClass}
                value={draft.city ?? ""}
                required
                onChange={(e) => patch("city", e.target.value)}
              />
            </label>
            <label className="block text-sm sm:col-span-2">
              <FieldLabel>{t("sell.voivodeship")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.voivodeship ?? ""}
                required
                onChange={(e) => patch("voivodeship", e.target.value)}
              >
                <option value="">{t("common.choose")}</option>
                {options?.voivodeships.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="font-display text-lg font-semibold">{t("sell.section.desc")}</h2>
          <label className="block text-sm">
            <FieldLabel>{t("sell.description")}</FieldLabel>
            <textarea
              className={inputClass}
              rows={4}
              required
              value={draft.description ?? ""}
              onChange={(e) => patch("description", e.target.value)}
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="block text-sm">
              <FieldLabel>{t("sell.color")}</FieldLabel>
              <select
                className={inputClass}
                value={draft.color ?? ""}
                onChange={(e) => patch("color", e.target.value || null)}
              >
                <option value="">{t("common.choose")}</option>
                {draft.color && !options?.colors?.some((o) => o.value === draft.color) && (
                  <option value={draft.color}>{cat("color", draft.color, draft.color)}</option>
                )}
                {options?.colors?.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("color", o.value, o.label)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.seats")}</FieldLabel>
              <input
                type="number"
                min={1}
                max={20}
                step={1}
                className={inputClass}
                value={draft.seats ?? ""}
                onChange={(e) => patch("seats", e.target.value === "" ? null : e.target.value)}
              />
            </label>
            <label className="block text-sm">
              <FieldLabel>{t("sell.doors")}</FieldLabel>
              <input
                type="number"
                min={1}
                max={10}
                step={1}
                className={inputClass}
                value={draft.doors ?? ""}
                onChange={(e) => patch("doors", e.target.value === "" ? null : e.target.value)}
              />
            </label>
          </div>
          <div className="space-y-1">
            <FieldLabel>{t("sell.equipment")}</FieldLabel>
            <EquipmentPicker
              categories={options?.equipment_categories ?? []}
              value={equipment}
              onChange={(next) => patch("equipment", next)}
              placeholder={t("sell.equipment")}
            />
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="font-display text-lg font-semibold">{t("sell.section.photos")}</h2>
          <div className="block text-sm">
            <FieldLabel>{t("sell.photosHint")}</FieldLabel>
            <FilePicker multiple onChange={(list) => setFiles(list)} />
          </div>
        </section>

        {error && <p className="text-sm text-red-600">{error}</p>}
        <button
          type="submit"
          disabled={busy}
          className="rounded-xl bg-accent px-4 py-2 font-medium text-white disabled:opacity-50"
        >
          {t("sell.submit")}
        </button>
      </I18nForm>
    </div>
  );
}
