import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiError, errorMessage } from "./errors";

describe("errorMessage", () => {
  it("translates a coded error into the requested language", () => {
    const body = '{"detail":"Invalid or expired verification link","code":"verify_link_invalid"}';

    expect(errorMessage(400, "Bad Request", body, "pl")).toBe(
      "Link weryfikacyjny jest nieprawidłowy lub został już użyty.",
    );
    expect(errorMessage(400, "Bad Request", body, "en")).toBe(
      "This verification link is invalid or has already been used.",
    );
  });

  it("falls back to the English detail for a code it does not know", () => {
    const body = '{"detail":"Something new went wrong","code":"brand_new_code"}';

    expect(errorMessage(400, "Bad Request", body, "pl")).toBe("Something new went wrong");
    expect(errorMessage(400, "Bad Request", '{"detail":"No code here"}', "pl")).toBe("No code here");
  });

  it("turns validation issues into one translated line per field, without the submitted input", () => {
    const body = JSON.stringify({
      detail: [
        {
          type: "string_too_short",
          loc: ["body", "phone"],
          msg: "String should have at least 7 characters",
          input: "12",
          ctx: { min_length: 7 },
        },
        {
          type: "passwords_mismatch",
          loc: ["body", "password_confirm"],
          msg: "Passwords do not match",
          input: "secret1",
        },
        { type: "brand_new_rule", loc: ["body", "nickname"], msg: "Value error, Nickname is taken", input: "x" },
        { type: "value_error", loc: ["body"], msg: "Value error, Something about the whole form", input: {} },
      ],
    });

    const message = errorMessage(422, "Unprocessable Entity", body, "en");

    expect(message).toBe(
      "Phone number: Must be at least 7 characters long.\n" +
        "Confirm password: Passwords do not match.\n" +
        "nickname: Nickname is taken\n" +
        "Something about the whole form",
    );
    expect(message).not.toContain("secret1");
  });

  it("names the field the way the form does, in Polish too", () => {
    const body = JSON.stringify({
      detail: [{ type: "capacity_required", loc: ["body", "engine_capacity_cc"], msg: "Engine capacity is required" }],
    });

    expect(errorMessage(422, "Unprocessable Entity", body, "pl")).toBe(
      "Pojemność (cm³): Wymagane, chyba że pojazd jest elektryczny.",
    );
  });

  it("falls back to the status for bodies that are not API errors", () => {
    expect(errorMessage(502, "Bad Gateway", "<html><body>nginx</body></html>")).toBe("502 Bad Gateway");
    expect(errorMessage(500, "", "")).toBe("500");
    expect(errorMessage(404, "Not Found", '{"detail":[]}')).toBe("404 Not Found");
  });
});

describe("apiError", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("keeps the status and the code next to a message in the UI language (from <html lang>)", async () => {
    vi.stubGlobal("document", { documentElement: { lang: "en" } });
    const res = new Response('{"detail":"Listing not found","code":"listing_not_found"}', {
      status: 404,
      statusText: "Not Found",
    });

    const error = await apiError(res);

    expect(error).toBeInstanceOf(ApiError);
    expect([error.status, error.code, error.message]).toEqual([
      404,
      "listing_not_found",
      "This listing does not exist or has been removed.",
    ]);
  });
});
