/** An API request that returned an error status; `message` is meant to be shown to the user. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type ValidationIssue = { loc?: unknown; msg?: unknown };

/** One readable line per validation issue: "field: message" (FastAPI 422 `detail` list). */
function validationMessage(issues: ValidationIssue[]): string | null {
  const lines = issues
    .filter((issue) => typeof issue.msg === "string")
    .map((issue) => {
      // Pydantic prefixes messages raised by custom validators with "Value error, ".
      const msg = (issue.msg as string).replace(/^Value error, /, "");
      const loc = Array.isArray(issue.loc) ? issue.loc : [];
      const field = loc.length > 1 ? String(loc[loc.length - 1]) : null;
      return field ? `${field}: ${msg}` : msg;
    });
  return lines.length ? lines.join("\n") : null;
}

/**
 * The text to show for an error response. FastAPI sends `{"detail": "..."}` or, for
 * validation errors, `{"detail": [{loc, msg, input}, ...]}`; anything else (a proxy's HTML
 * page, an empty body) gets a status line instead of the raw body. The `input` of a
 * validation issue is never shown: it echoes what was sent, passwords included.
 */
export function errorMessage(status: number, statusText: string, body: string): string {
  try {
    const detail = (JSON.parse(body) as { detail?: unknown } | null)?.detail;
    if (typeof detail === "string" && detail.trim()) return detail;
    if (Array.isArray(detail)) {
      const message = validationMessage(detail as ValidationIssue[]);
      if (message) return message;
    }
  } catch {
    /* not JSON */
  }
  return `${status}${statusText ? ` ${statusText}` : ""}`;
}

export async function apiError(res: Response): Promise<ApiError> {
  const body = await res.text().catch(() => "");
  return new ApiError(errorMessage(res.status, res.statusText, body), res.status);
}
