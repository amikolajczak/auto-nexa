import { useEffect, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../api/client";
import ImageGallery from "../components/ImageGallery";
import { useCatalogLabel, useI18n } from "../i18n";
import { useAuth } from "../state/auth";

function Row({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <dt className="text-slate-500">{label}</dt>
      <dd className="font-medium">{value ?? "—"}</dd>
    </div>
  );
}

export default function ListingDetailPage() {
  const { id } = useParams();
  const { token } = useAuth();
  const { t, locale } = useI18n();
  const cat = useCatalogLabel();
  const [listing, setListing] = useState<api.Listing | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isOwner, setIsOwner] = useState(false);
  const [categories, setCategories] = useState<api.EquipmentCategory[]>([]);

  useEffect(() => {
    if (!id) return;
    api
      .fetchCatalogOptions()
      .then((opt) => setCategories(opt.equipment_categories ?? []))
      .catch(() => setCategories([]));
    api
      .fetchListing(Number(id))
      .then(async (item) => {
        setListing(item);
        if (token) {
          try {
            const me = await api.fetchMe(token);
            setIsOwner(me.id === item.owner_id);
          } catch {
            setIsOwner(false);
          }
        } else {
          setIsOwner(false);
        }
      })
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, [id, token]);

  if (error) return <p className="text-red-600">{error}</p>;
  if (!listing) return <p>{t("common.loading")}</p>;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link to="/" className="text-sm text-accent">
          {t("listing.back")}
        </Link>
        {isOwner && (
          <Link
            to={`/my-listings/${listing.id}/edit`}
            className="rounded-xl bg-accent px-4 py-2 text-sm font-medium text-white"
          >
            {t("common.edit")}
          </Link>
        )}
      </div>
      <h1 className="font-display text-3xl font-bold">{listing.title}</h1>
      <p className="text-2xl font-semibold text-accent">
        {Number(listing.price).toLocaleString(locale)} {t("common.currency")}
      </p>
      <p className="text-sm text-slate-600">
        {listing.city}, {listing.voivodeship} ·{" "}
        {listing.seller_type === "company" ? t("listing.company") : t("listing.private")} ·{" "}
        {listing.offer_type === "leasing" ? t("listing.leasing") : t("listing.sale")}
      </p>
      {(listing.contact_first_name || listing.contact_phone) && (
        <p className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700">
          {t("listing.contact")}: <span className="font-medium">{listing.contact_first_name || "—"}</span>
          {listing.contact_phone ? (
            <>
              {" "}
              ·{" "}
              <a className="font-medium text-accent hover:underline" href={`tel:${listing.contact_phone}`}>
                {listing.contact_phone}
              </a>
            </>
          ) : null}
        </p>
      )}
      <ImageGallery images={listing.images} alt={listing.title} />
      <dl className="grid grid-cols-2 gap-2 rounded-2xl border border-slate-200 bg-white p-4 text-sm md:grid-cols-3">
        <Row label={t("listing.make")} value={listing.make} />
        <Row label={t("listing.model")} value={listing.model} />
        <Row label={t("listing.generation")} value={listing.generation} />
        <Row label={t("listing.year")} value={listing.year} />
        <Row label={t("listing.mileage")} value={`${listing.mileage.toLocaleString(locale)} ${t("common.km")}`} />
        <Row label={t("listing.fuel")} value={cat("fuel", listing.fuel, listing.fuel)} />
        <Row
          label={t("listing.capacity")}
          value={listing.engine_capacity_cc != null ? `${listing.engine_capacity_cc} cm³` : null}
        />
        <Row label={t("listing.power")} value={`${listing.engine_power_hp} KM`} />
        <Row
          label={t("listing.transmission")}
          value={cat("transmission", listing.transmission, listing.transmission)}
        />
        <Row label={t("listing.drivetrain")} value={cat("drivetrain", listing.drivetrain, listing.drivetrain)} />
        <Row label={t("listing.body")} value={cat("body", listing.body_type, listing.body_type)} />
        <Row label={t("listing.vin")} value={listing.vin} />
        <Row label={t("listing.plate")} value={listing.plate_number} />
        <Row label={t("listing.firstReg")} value={listing.first_registration_date} />
        <Row
          label={t("listing.firstRegCountry")}
          value={listing.first_registration_country && cat("country", listing.first_registration_country)}
        />
        <Row
          label={t("listing.currentRegCountry")}
          value={listing.current_registration_country && cat("country", listing.current_registration_country)}
        />
        <Row
          label={t("listing.status")}
          value={cat("condition", listing.vehicle_condition, listing.vehicle_condition)}
        />
        <Row label={t("listing.damage")} value={cat("damage", listing.damage_status, listing.damage_status)} />
        <Row label={t("listing.steering")} value={cat("steering", listing.steering, listing.steering)} />
        <Row label={t("listing.color")} value={cat("color", listing.color ?? "", listing.color ?? undefined)} />
        <Row label={t("listing.seats")} value={listing.seats} />
        <Row label={t("listing.doors")} value={listing.doors} />
      </dl>
      <aside className="rounded-2xl border border-teal-200 bg-teal-50/80 px-4 py-3 text-sm text-slate-700">
        <p>{t("listing.historyNote")}</p>
        <a
          href="https://historiapojazdu.gov.pl/"
          target="_blank"
          rel="noopener noreferrer"
          className="mt-2 inline-block font-medium text-accent underline-offset-2 hover:underline"
        >
          {t("listing.historyLink")}
        </a>
      </aside>
      {listing.equipment?.length > 0 && (
        <div className="space-y-2">
          <h2 className="font-display text-lg font-semibold">{t("listing.equipment")}</h2>
          <div className="flex flex-wrap gap-2">
            {listing.equipment.map((e) => (
              <span key={e} className="rounded-full border border-slate-200 px-2 py-0.5 text-xs text-slate-600">
                {cat("equip", e, categories.flatMap((c) => c.options).find((o) => o.value === e)?.label ?? e)}
              </span>
            ))}
          </div>
        </div>
      )}
      <p className="whitespace-pre-wrap text-slate-700">{listing.description}</p>
    </div>
  );
}
