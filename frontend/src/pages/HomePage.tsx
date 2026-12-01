import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import * as api from "../api/client";
import EquipmentPicker from "../components/EquipmentPicker";
import { useCatalogLabel, useI18n } from "../i18n";
import { useCopilot } from "../state/copilot";

const ADVANCED_KEYS: (keyof api.SearchFilters)[] = [
  "transmission",
  "drivetrain",
  "doors",
  "seats",
  "color",
  "damage_status",
  "vehicle_condition",
  "steering",
  "vin",
  "plate_number",
  "first_registration_date_min",
  "first_registration_date_max",
  "first_registration_country",
  "current_registration_country",
  "seller_type",
  "offer_type",
  "city",
  "voivodeship",
  "equipment",
];

const NUMBER_KEYS = new Set([
  "year_min",
  "year_max",
  "price_min",
  "price_max",
  "mileage_min",
  "mileage_max",
  "engine_capacity_cc_min",
  "engine_capacity_cc_max",
  "engine_power_hp_min",
  "engine_power_hp_max",
  "seats",
  "doors",
]);

const inputClass = "rounded-lg border border-slate-200 px-2 py-1.5 text-sm";

function FilterGroup({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="space-y-2">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</h3>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-3 lg:grid-cols-6">{children}</div>
    </div>
  );
}

export default function HomePage() {
  const { t, locale } = useI18n();
  const cat = useCatalogLabel();
  const { filters, setFilters } = useCopilot();
  const [items, setItems] = useState<api.Listing[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [options, setOptions] = useState<api.CatalogOptions | null>(null);
  const [makes, setMakes] = useState<string[]>([]);
  const [models, setModels] = useState<string[]>([]);
  const [advancedOpen, setAdvancedOpen] = useState(false);

  const advancedCount = useMemo(() => {
    let n = 0;
    for (const key of ADVANCED_KEYS) {
      const v = filters[key];
      if (v === undefined || v === null || v === "") continue;
      if (Array.isArray(v) && v.length === 0) continue;
      n += 1;
    }
    return n;
  }, [filters]);

  useEffect(() => {
    if (advancedCount > 0) setAdvancedOpen(true);
  }, [advancedCount]);

  useEffect(() => {
    (async () => {
      try {
        const [m, opt] = await Promise.all([api.fetchMakes(), api.fetchCatalogOptions()]);
        setMakes(m.items);
        setOptions(opt);
      } catch {
        /* ignore */
      }
    })();
  }, []);

  useEffect(() => {
    if (!filters.make) {
      setModels([]);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const res = await api.fetchModels(filters.make!);
        if (!cancelled) setModels(res.items);
      } catch {
        if (!cancelled) setModels([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [filters.make]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { title: _drop, ...rest } = filters as api.SearchFilters & { title?: string | null };
        const res = await api.fetchListings(rest);
        if (!cancelled) {
          setItems(res.items);
          setTotal(res.total);
          setError(null);
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [filters]);

  function updateField<K extends keyof api.SearchFilters>(key: K, value: string) {
    setFilters((f) => ({
      ...f,
      [key]: value === "" ? null : NUMBER_KEYS.has(key) ? Number(value) : value,
    }));
  }

  return (
    <div className="relative pb-8">
      <section>
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="font-display text-3xl font-bold tracking-tight">{t("home.title")}</h1>
            <p className="text-slate-600">{t("home.activeCount", { count: total })}</p>
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <span className="whitespace-nowrap">{t("home.sort")}</span>
            <select
              className={inputClass}
              value={filters.sort ?? "created_at_desc"}
              onChange={(e) => updateField("sort", e.target.value)}
              aria-label={t("home.sort")}
            >
              <option value="created_at_desc">{t("home.sort.created_at_desc")}</option>
              <option value="created_at_asc">{t("home.sort.created_at_asc")}</option>
              <option value="price_asc">{t("home.sort.price_asc")}</option>
              <option value="price_desc">{t("home.sort.price_desc")}</option>
              <option value="year_desc">{t("home.sort.year_desc")}</option>
              <option value="year_asc">{t("home.sort.year_asc")}</option>
              <option value="mileage_asc">{t("home.sort.mileage_asc")}</option>
              <option value="mileage_desc">{t("home.sort.mileage_desc")}</option>
            </select>
          </label>
        </div>

        <div className="mb-3 space-y-4 rounded-2xl border border-slate-200 bg-white p-3">
          <FilterGroup title={t("home.group.vehicle")}>
            <select
              className={inputClass}
              value={filters.make ?? ""}
              onChange={(e) => setFilters((f) => ({ ...f, make: e.target.value || null, model: null }))}
            >
              <option value="">{t("home.make")}</option>
              {makes.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
            <select
              className={inputClass}
              value={filters.model ?? ""}
              disabled={!filters.make}
              onChange={(e) => updateField("model", e.target.value)}
            >
              <option value="">{t("home.model")}</option>
              {models.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
            <input
              className={inputClass}
              placeholder={t("home.yearFrom")}
              value={filters.year_min ?? ""}
              onChange={(e) => updateField("year_min", e.target.value)}
            />
            <input
              className={inputClass}
              placeholder={t("home.yearTo")}
              value={filters.year_max ?? ""}
              onChange={(e) => updateField("year_max", e.target.value)}
            />
            <input
              className={inputClass}
              placeholder={t("home.mileageFrom")}
              value={filters.mileage_min ?? ""}
              onChange={(e) => updateField("mileage_min", e.target.value)}
            />
            <input
              className={inputClass}
              placeholder={t("home.mileageTo")}
              value={filters.mileage_max ?? ""}
              onChange={(e) => updateField("mileage_max", e.target.value)}
            />
          </FilterGroup>

          <FilterGroup title={t("home.group.price")}>
            <input
              className={inputClass}
              placeholder={t("home.priceFrom")}
              value={filters.price_min ?? ""}
              onChange={(e) => updateField("price_min", e.target.value)}
            />
            <input
              className={inputClass}
              placeholder={t("home.priceTo")}
              value={filters.price_max ?? ""}
              onChange={(e) => updateField("price_max", e.target.value)}
            />
          </FilterGroup>

          <FilterGroup title={t("home.group.engine")}>
            <input
              className={inputClass}
              placeholder={t("home.capacityFrom")}
              value={filters.engine_capacity_cc_min ?? ""}
              onChange={(e) => updateField("engine_capacity_cc_min", e.target.value)}
            />
            <input
              className={inputClass}
              placeholder={t("home.capacityTo")}
              value={filters.engine_capacity_cc_max ?? ""}
              onChange={(e) => updateField("engine_capacity_cc_max", e.target.value)}
            />
            <input
              className={inputClass}
              placeholder={t("home.powerFrom")}
              value={filters.engine_power_hp_min ?? ""}
              onChange={(e) => updateField("engine_power_hp_min", e.target.value)}
            />
            <input
              className={inputClass}
              placeholder={t("home.powerTo")}
              value={filters.engine_power_hp_max ?? ""}
              onChange={(e) => updateField("engine_power_hp_max", e.target.value)}
            />
            <select
              className={inputClass}
              value={filters.fuel ?? ""}
              onChange={(e) => updateField("fuel", e.target.value)}
            >
              <option value="">{t("home.fuel")}</option>
              {options?.fuels.map((o) => (
                <option key={o.value} value={o.value}>
                  {cat("fuel", o.value, o.label)}
                </option>
              ))}
            </select>
          </FilterGroup>
        </div>

        <button
          type="button"
          className="mb-3 text-sm font-medium text-accent underline-offset-2 hover:underline"
          onClick={() => setAdvancedOpen((v) => !v)}
        >
          {advancedOpen ? t("home.advancedHide") : t("home.advancedShow")}
          {advancedCount > 0 ? ` (${advancedCount})` : ""}
        </button>

        {advancedOpen && (
          <div className="mb-4 space-y-4 rounded-2xl border border-slate-200 bg-white p-3">
            <FilterGroup title={t("home.group.transmission")}>
              <select
                className={inputClass}
                value={filters.transmission ?? ""}
                onChange={(e) => updateField("transmission", e.target.value)}
              >
                <option value="">{t("home.transmission")}</option>
                {options?.transmissions.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("transmission", o.value, o.label)}
                  </option>
                ))}
              </select>
              <select
                className={inputClass}
                value={filters.drivetrain ?? ""}
                onChange={(e) => updateField("drivetrain", e.target.value)}
              >
                <option value="">{t("home.drivetrain")}</option>
                {options?.drivetrains.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("drivetrain", o.value, o.label)}
                  </option>
                ))}
              </select>
            </FilterGroup>

            <FilterGroup title={t("home.group.body")}>
              <input
                className={inputClass}
                placeholder={t("home.doors")}
                value={filters.doors ?? ""}
                onChange={(e) => updateField("doors", e.target.value)}
              />
              <input
                className={inputClass}
                placeholder={t("home.seats")}
                value={filters.seats ?? ""}
                onChange={(e) => updateField("seats", e.target.value)}
              />
              <select
                className={inputClass}
                value={filters.color ?? ""}
                onChange={(e) => updateField("color", e.target.value)}
              >
                <option value="">{t("home.color")}</option>
                {options?.colors?.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("color", o.value, o.label)}
                  </option>
                ))}
              </select>
            </FilterGroup>

            <FilterGroup title={t("home.group.condition")}>
              <select
                className={inputClass}
                value={filters.damage_status ?? ""}
                onChange={(e) => updateField("damage_status", e.target.value)}
              >
                <option value="">{t("home.damage")}</option>
                {options?.damage_statuses.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("damage", o.value, o.label)}
                  </option>
                ))}
              </select>
              <select
                className={inputClass}
                value={filters.vehicle_condition ?? ""}
                onChange={(e) => updateField("vehicle_condition", e.target.value)}
              >
                <option value="">{t("home.condition")}</option>
                {options?.vehicle_conditions.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("condition", o.value, o.label)}
                  </option>
                ))}
              </select>
              <select
                className={inputClass}
                value={filters.steering ?? ""}
                onChange={(e) => updateField("steering", e.target.value)}
              >
                <option value="">{t("home.steering")}</option>
                {options?.steerings.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("steering", o.value, o.label)}
                  </option>
                ))}
              </select>
            </FilterGroup>

            <FilterGroup title={t("home.group.vin")}>
              <input
                className={inputClass}
                placeholder={t("home.vin")}
                value={filters.vin ?? ""}
                onChange={(e) => updateField("vin", e.target.value)}
              />
              <input
                className={inputClass}
                placeholder={t("home.plate")}
                value={filters.plate_number ?? ""}
                onChange={(e) => updateField("plate_number", e.target.value)}
              />
              <input
                type="date"
                className={inputClass}
                value={filters.first_registration_date_min ?? ""}
                onChange={(e) => updateField("first_registration_date_min", e.target.value)}
                title={t("home.regDateFrom")}
              />
              <input
                type="date"
                className={inputClass}
                value={filters.first_registration_date_max ?? ""}
                onChange={(e) => updateField("first_registration_date_max", e.target.value)}
                title={t("home.regDateTo")}
              />
              <select
                className={inputClass}
                value={filters.first_registration_country ?? ""}
                onChange={(e) => updateField("first_registration_country", e.target.value)}
              >
                <option value="">{t("home.regCountryFirst")}</option>
                {options?.countries.map((c) => (
                  <option key={c} value={c}>
                    {cat("country", c, c)}
                  </option>
                ))}
              </select>
              <select
                className={inputClass}
                value={filters.current_registration_country ?? ""}
                onChange={(e) => updateField("current_registration_country", e.target.value)}
              >
                <option value="">{t("home.regCountryCurrent")}</option>
                {options?.countries.map((c) => (
                  <option key={c} value={c}>
                    {cat("country", c, c)}
                  </option>
                ))}
              </select>
            </FilterGroup>

            <FilterGroup title={t("home.group.seller")}>
              <select
                className={inputClass}
                value={filters.seller_type ?? ""}
                onChange={(e) => updateField("seller_type", e.target.value)}
              >
                <option value="">{t("home.seller")}</option>
                {options?.seller_types.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("seller", o.value, o.label)}
                  </option>
                ))}
              </select>
              <select
                className={inputClass}
                value={filters.offer_type ?? ""}
                onChange={(e) => updateField("offer_type", e.target.value)}
              >
                <option value="">{t("home.offerType")}</option>
                {options?.offer_types.map((o) => (
                  <option key={o.value} value={o.value}>
                    {cat("offer", o.value, o.label)}
                  </option>
                ))}
              </select>
              <input
                className={inputClass}
                placeholder={t("home.city")}
                value={filters.city ?? ""}
                onChange={(e) => updateField("city", e.target.value)}
              />
              <select
                className={inputClass}
                value={filters.voivodeship ?? ""}
                onChange={(e) => updateField("voivodeship", e.target.value)}
              >
                <option value="">{t("home.voivodeship")}</option>
                {options?.voivodeships.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </FilterGroup>

            <FilterGroup title={t("home.group.equipment")}>
              <div className="col-span-full md:col-span-3 lg:col-span-6">
                <EquipmentPicker
                  categories={options?.equipment_categories ?? []}
                  value={filters.equipment ?? []}
                  onChange={(next) => setFilters((f) => ({ ...f, equipment: next.length ? next : null }))}
                  placeholder={t("home.equipmentPlaceholder")}
                />
              </div>
            </FilterGroup>
          </div>
        )}

        {error && <p className="mb-3 text-sm text-red-600">{error}</p>}

        {!error && items.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center">
            <p className="font-medium text-slate-800">{t("home.emptyTitle")}</p>
            <p className="mt-1 text-sm text-slate-600">{t("home.emptyHint")}</p>
            <button
              type="button"
              className="mt-4 text-sm font-medium text-accent hover:underline"
              onClick={() => setFilters({})}
            >
              {t("common.clearAll")}
            </button>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {items.map((item) => {
              const img = item.images.find((i) => i.is_primary) || item.images[0];
              return (
                <Link
                  key={item.id}
                  to={`/listings/${item.id}`}
                  className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
                >
                  <div className="aspect-[16/10] bg-slate-100">
                    {img ? (
                      <img src={img.url} alt={item.title} className="h-full w-full object-cover" />
                    ) : (
                      <div className="flex h-full items-center justify-center text-slate-400">
                        {t("common.noPhoto")}
                      </div>
                    )}
                  </div>
                  <div className="p-3">
                    <h3 className="font-display font-semibold">{item.title}</h3>
                    <p className="text-sm text-slate-600">
                      {item.year} · {item.mileage.toLocaleString(locale)} {t("common.km")} ·{" "}
                      {cat("fuel", item.fuel, item.fuel)}
                      {item.city ? ` · ${item.city}` : ""}
                    </p>
                    <p className="mt-1 text-lg font-bold text-accent">
                      {Number(item.price).toLocaleString(locale)} {t("common.currency")}
                    </p>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
