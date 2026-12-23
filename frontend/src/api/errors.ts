import { currentLang, translate } from "../i18n/translate";
import type { Lang } from "../i18n/types";

/**
 * An API request that returned an error status. `message` is meant to be shown to the user,
 * in the UI language; `code` is the backend's stable error code (ADR 0012), when it sent one.
 */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** Form labels for request fields, so a validation issue names the field the user sees. */
const FIELD_LABELS: Record<string, string> = {
  first_name: "auth.firstName",
  last_name: "auth.lastName",
  email: "auth.email",
  phone: "auth.phone",
  password: "auth.password",
  password_confirm: "auth.passwordConfirm",
  title: "sell.titleField",
  make: "sell.make",
  model: "sell.model",
  generation: "sell.generation",
  year: "sell.year",
  mileage: "sell.mileage",
  price: "sell.price",
  fuel: "sell.fuel",
  engine_capacity_cc: "sell.capacity",
  engine_power_hp: "sell.power",
  transmission: "sell.transmission",
  drivetrain: "sell.drivetrain",
  body_type: "sell.body",
  vin: "sell.vin",
  plate_number: "sell.plate",
  first_registration_date: "sell.firstRegDate",
  first_registration_country: "sell.firstRegCountry",
  current_registration_country: "sell.currentRegCountry",
  vehicle_condition: "sell.condition",
  damage_status: "sell.damage",
  steering: "sell.steering",
  seller_type: "sell.sellerType",
  offer_type: "sell.offerType",
  city: "sell.city",
  voivodeship: "sell.voivodeship",
  description: "sell.description",
  color: "sell.color",
  seats: "sell.seats",
  doors: "sell.doors",
  equipment: "sell.equipment",
};

type ValidationIssue = { type?: unknown; loc?: unknown; msg?: unknown; ctx?: unknown };

/** The scalar values of a validation issue's context (limits such as `min_length`), for interpolation. */
function contextVars(ctx: unknown): Record<string, string | number> {
  if (!ctx || typeof ctx !== "object") return {};
  return Object.fromEntries(
    Object.entries(ctx).filter((entry): entry is [string, string | number] =>
      ["string", "number"].includes(typeof entry[1]),
    ),
  );
}

/**
 * One line per validation issue: "Field: message". The issue's `type` (a pydantic error type or
 * one of the backend's own rule codes) picks the translation; its English `msg` is the fallback.
 */
function validationMessage(issues: ValidationIssue[], lang: Lang): string | null {
  const lines = issues
    .filter((issue) => typeof issue.msg === "string")
    .map((issue) => {
      // Pydantic prefixes messages raised by custom validators with "Value error, ".
      const english = (issue.msg as string).replace(/^Value error, /, "");
      const msg =
        typeof issue.type === "string"
          ? translate(lang, `validation.${issue.type}`, contextVars(issue.ctx), english)
          : english;
      const loc = Array.isArray(issue.loc) ? issue.loc : [];
      const field = loc.length > 1 ? String(loc[loc.length - 1]) : null;
      if (!field) return msg;
      return `${FIELD_LABELS[field] ? translate(lang, FIELD_LABELS[field]) : field}: ${msg}`;
    });
  return lines.length ? lines.join("\n") : null;
}

/** The text for a coded backend message or error: its translation, or the English text it came with. */
export function codedText(prefix: "error" | "message", code: unknown, english: string, lang = currentLang()) {
  return typeof code === "string" && code ? translate(lang, `${prefix}.${code}`, undefined, english) : english;
}

/**
 * Read an error response. The backend sends `{"detail": "...", "code": "..."}` or, for
 * validation errors, `{"detail": [{type, loc, msg, ctx, input}, ...]}`; anything else (a proxy's
 * HTML page, an empty body) gets a status line instead of the raw body. The `input` of a
 * validation issue is never shown: it echoes what was sent, passwords included.
 */
function readError(status: number, statusText: string, body: string, lang: Lang) {
  try {
    const parsed = JSON.parse(body) as { detail?: unknown; code?: unknown } | null;
    const detail = parsed?.detail;
    const code = typeof parsed?.code === "string" ? parsed.code : null;
    if (typeof detail === "string" && detail.trim()) return { message: codedText("error", code, detail, lang), code };
    if (Array.isArray(detail)) {
      const message = validationMessage(detail as ValidationIssue[], lang);
      if (message) return { message, code };
    }
  } catch {
    /* not JSON */
  }
  return { message: `${status}${statusText ? ` ${statusText}` : ""}`, code: null };
}

/** The text to show for an error response, in `lang` (the UI language by default). */
export function errorMessage(status: number, statusText: string, body: string, lang = currentLang()): string {
  return readError(status, statusText, body, lang).message;
}

export async function apiError(res: Response): Promise<ApiError> {
  const body = await res.text().catch(() => "");
  const { message, code } = readError(res.status, res.statusText, body, currentLang());
  return new ApiError(message, res.status, code);
}
