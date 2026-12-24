import { currentLang } from "../i18n/translate";
import { apiBaseUrl } from "./baseUrl";
import { ApiError, apiError, codedText } from "./errors";

/** A message for the user; `code` picks its translation (ADR 0012), `message` is the English fallback. */
export type ApiMessage = { message: string; code: string };

const API_URL = apiBaseUrl(import.meta.env.VITE_API_URL);

export type ListingImage = {
  id: number;
  url: string;
  content_type: string;
  sort_order: number;
  is_primary: boolean;
};

export type Listing = {
  id: number;
  owner_id: number;
  title: string;
  make: string;
  model: string;
  /** null when the model has no catalogued generations */
  generation: string | null;
  year: number;
  mileage: number;
  fuel: string;
  /** null for electric vehicles */
  engine_capacity_cc: number | null;
  engine_power_hp: number;
  transmission: string;
  drivetrain: string;
  body_type: string;
  price: string | number;
  vin: string;
  /** registration fields are null for new or not-yet-registered vehicles */
  plate_number: string | null;
  first_registration_date: string | null;
  first_registration_country: string | null;
  current_registration_country: string | null;
  vehicle_condition: string;
  damage_status: string;
  steering: string;
  seller_type: string;
  offer_type: string;
  contact_first_name: string;
  contact_phone: string;
  city: string;
  voivodeship: string;
  color: string | null;
  seats: number | null;
  doors: number | null;
  equipment: string[];
  description: string;
  status: string;
  created_at: string;
  updated_at: string;
  images: ListingImage[];
};

export type ListingDraft = {
  title?: string | null;
  make?: string | null;
  model?: string | null;
  generation?: string | null;
  year?: number | string | null;
  mileage?: number | string | null;
  fuel?: string | null;
  engine_capacity_cc?: number | string | null;
  engine_power_hp?: number | string | null;
  transmission?: string | null;
  drivetrain?: string | null;
  body_type?: string | null;
  price?: number | string | null;
  vin?: string | null;
  plate_number?: string | null;
  first_registration_date?: string | null;
  first_registration_country?: string | null;
  current_registration_country?: string | null;
  vehicle_condition?: string | null;
  damage_status?: string | null;
  steering?: string | null;
  seller_type?: string | null;
  offer_type?: string | null;
  city?: string | null;
  voivodeship?: string | null;
  description?: string | null;
  color?: string | null;
  seats?: number | string | null;
  doors?: number | string | null;
  equipment?: string[] | null;
};

export type SearchFilters = {
  make?: string | null;
  model?: string | null;
  generation?: string | null;
  year_min?: number | null;
  year_max?: number | null;
  price_min?: number | null;
  price_max?: number | null;
  fuel?: string | null;
  mileage_min?: number | null;
  mileage_max?: number | null;
  engine_capacity_cc_min?: number | null;
  engine_capacity_cc_max?: number | null;
  engine_power_hp_min?: number | null;
  engine_power_hp_max?: number | null;
  transmission?: string | null;
  drivetrain?: string | null;
  body_type?: string | null;
  vin?: string | null;
  plate_number?: string | null;
  first_registration_date_min?: string | null;
  first_registration_date_max?: string | null;
  first_registration_country?: string | null;
  current_registration_country?: string | null;
  vehicle_condition?: string | null;
  damage_status?: string | null;
  steering?: string | null;
  seller_type?: string | null;
  offer_type?: string | null;
  city?: string | null;
  voivodeship?: string | null;
  title?: string | null;
  color?: string | null;
  seats?: number | null;
  doors?: number | null;
  equipment?: string[] | null;
  /** price|year|mileage|created_at + _asc|_desc */
  sort?: string | null;
};

export type CatalogOption = { value: string; label: string };

export type EquipmentCategory = {
  id: string;
  label: string;
  exclusive: boolean;
  options: CatalogOption[];
};

export type CatalogOptions = {
  fuels: CatalogOption[];
  transmissions: CatalogOption[];
  drivetrains: CatalogOption[];
  body_types: CatalogOption[];
  vehicle_conditions: CatalogOption[];
  damage_statuses: CatalogOption[];
  steerings: CatalogOption[];
  seller_types: CatalogOption[];
  offer_types: CatalogOption[];
  countries: string[];
  voivodeships: string[];
  colors: CatalogOption[];
  equipment: CatalogOption[];
  equipment_categories: EquipmentCategory[];
};

/** A knowledge-base passage the answer cites; `ref` matches the [n] markers in the answer. */
export type SourceRef = {
  ref: number;
  document_id: number;
  title: string;
  heading?: string | null;
  excerpt: string;
};

export type CopilotResponse = {
  /** Send back with the next turn; may differ from the one sent (a new thread was started). */
  thread_id: string;
  intent: string;
  assistant_message: string;
  listing_draft?: ListingDraft | null;
  filters?: SearchFilters | null;
  missing_fields: string[];
  sources: SourceRef[];
  /** Language of a knowledge-base answer; differs from the UI language when the question did. */
  answer_language?: "pl" | "en" | null;
  latency_ms?: number | null;
};

function authHeaders(token?: string | null): HeadersInit {
  const headers: HeadersInit = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

export type RegisterPayload = {
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
  password: string;
  password_confirm: string;
};

export async function register(payload: RegisterPayload) {
  const res = await fetch(`${API_URL}/api/auth/register`, {
    method: "POST",
    headers: authHeaders(),
    // The verification email is written in the UI language (ADR 0013).
    body: JSON.stringify({ ...payload, language: currentLang() }),
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<ApiMessage & { email: string }>;
}

export async function login(email: string, password: string) {
  const res = await fetch(`${API_URL}/api/auth/login`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<{ access_token: string }>;
}

export async function verifyEmail(token: string) {
  const res = await fetch(`${API_URL}/api/auth/verify-email?token=${encodeURIComponent(token)}`);
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<ApiMessage>;
}

export async function resendVerification(email: string) {
  const res = await fetch(`${API_URL}/api/auth/resend-verification`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ email, language: currentLang() }),
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<ApiMessage>;
}

export async function forgotPassword(email: string) {
  const res = await fetch(`${API_URL}/api/auth/forgot-password`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ email, language: currentLang() }),
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<ApiMessage>;
}

export async function resetPassword(token: string, password: string, password_confirm: string) {
  const res = await fetch(`${API_URL}/api/auth/reset-password`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ token, password, password_confirm }),
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<ApiMessage>;
}

export async function fetchListings(filters: SearchFilters & { page?: number } = {}) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([k, v]) => {
    if (v === undefined || v === null || v === "") return;
    if (Array.isArray(v)) {
      v.forEach((item) => params.append(k, String(item)));
    } else {
      params.set(k, String(v));
    }
  });
  const res = await fetch(`${API_URL}/api/listings?${params.toString()}`);
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<{ items: Listing[]; total: number; page: number; page_size: number }>;
}

export async function fetchListing(id: number) {
  const res = await fetch(`${API_URL}/api/listings/${id}`);
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<Listing>;
}

export async function createListing(token: string, body: Record<string, unknown>) {
  const res = await fetch(`${API_URL}/api/listings`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<Listing>;
}

export async function fetchMyListings(token: string) {
  const res = await fetch(`${API_URL}/api/listings/mine`, {
    headers: authHeaders(token),
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<{ items: Listing[]; total: number }>;
}

export async function updateListing(token: string, id: number, body: Record<string, unknown>) {
  const res = await fetch(`${API_URL}/api/listings/${id}`, {
    method: "PATCH",
    headers: authHeaders(token),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<Listing>;
}

export async function deleteListing(token: string, id: number) {
  const res = await fetch(`${API_URL}/api/listings/${id}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
  if (!res.ok) throw await apiError(res);
}

export async function uploadListingImage(token: string, listingId: number, file: File) {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_URL}/api/listings/${listingId}/images`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<Listing>;
}

export async function deleteListingImage(token: string, listingId: number, imageId: number) {
  const res = await fetch(`${API_URL}/api/listings/${listingId}/images/${imageId}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<Listing>;
}

export async function fetchMe(token: string) {
  const res = await fetch(`${API_URL}/api/auth/me`, {
    headers: authHeaders(token),
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<{ id: number; email: string }>;
}

export async function fetchCatalogOptions() {
  const res = await fetch(`${API_URL}/api/catalog/options`);
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<CatalogOptions>;
}

export async function fetchMakes() {
  const res = await fetch(`${API_URL}/api/catalog/makes`);
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<{ items: string[] }>;
}

export async function fetchModels(make: string) {
  const res = await fetch(`${API_URL}/api/catalog/models?make=${encodeURIComponent(make)}`);
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<{ items: string[] }>;
}

export async function fetchGenerations(make: string, model: string) {
  const params = new URLSearchParams({ make, model });
  const res = await fetch(`${API_URL}/api/catalog/generations?${params}`);
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<{ items: string[] }>;
}

/** Form state with empty strings as null, so Pydantic date/number fields accept it. */
function blankToNull<T extends object>(value: T | null | undefined): T | null {
  if (!value) return null;
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(value)) {
    if (v === "" || v === undefined) out[k] = null;
    else out[k] = v;
  }
  return out as T;
}

export function sanitizeDraft(draft: ListingDraft | null | undefined): ListingDraft | null {
  return blankToNull(draft);
}

export async function copilotTurn(
  token: string | null,
  payload: {
    message: string;
    /** Thread returned by the previous turn; null starts a new conversation. */
    threadId: string | null;
    draft?: ListingDraft | null;
    /** The search the user has now; a buy turn refines it (ADR 0014). */
    search?: SearchFilters | null;
    lang?: "pl" | "en";
  },
) {
  const body = {
    message: payload.message,
    thread_id: payload.threadId,
    lang: payload.lang ?? "pl",
    draft: sanitizeDraft(payload.draft),
    search: blankToNull(payload.search),
  };
  const res = await fetch(`${API_URL}/api/copilot/turn`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw await apiError(res);
  return res.json() as Promise<CopilotResponse>;
}

/** A failure reported inside the event stream, after the response had already started. */
export class CopilotStreamError extends ApiError {
  constructor(
    message: string,
    status: number,
    code: string | null,
    readonly retryAfter: number | null,
  ) {
    super(message, status, code);
    this.name = "CopilotStreamError";
  }
}

/**
 * One copilot turn over Server-Sent Events (ADR 0011). `onText` receives the knowledge-base
 * answer as it is generated; the returned response is final and its `assistant_message`
 * replaces the streamed text (citations are validated on the complete answer).
 */
export async function copilotTurnStream(
  token: string | null,
  payload: Parameters<typeof copilotTurn>[1],
  onText: (text: string) => void,
  signal?: AbortSignal,
): Promise<CopilotResponse> {
  const res = await fetch(`${API_URL}/api/copilot/turn/stream`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify({
      message: payload.message,
      thread_id: payload.threadId,
      lang: payload.lang ?? "pl",
      draft: sanitizeDraft(payload.draft),
      search: blankToNull(payload.search),
    }),
    signal,
  });
  // Authentication and rate limiting fail before the stream starts, as plain JSON errors.
  if (!res.ok || !res.body) throw await apiError(res);

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    let boundary: number;
    while ((boundary = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const event = /^event: (.*)$/m.exec(block)?.[1];
      const data = /^data: (.*)$/m.exec(block)?.[1];
      if (!event || data === undefined) continue;
      const parsed: unknown = JSON.parse(data);
      if (event === "delta") onText((parsed as { text: string }).text);
      else if (event === "done") return parsed as CopilotResponse;
      else if (event === "error") {
        const failure = parsed as { status: number; code: string; detail: string; retry_after: number | null };
        const message = codedText("error", failure.code, failure.detail);
        throw new CopilotStreamError(message, failure.status, failure.code, failure.retry_after);
      }
    }
  }
  throw new Error("The copilot stream ended without a reply.");
}
