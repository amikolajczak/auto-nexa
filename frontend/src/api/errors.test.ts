import { describe, expect, it } from "vitest";
import { ApiError, apiError, errorMessage } from "./errors";

describe("errorMessage", () => {
  it("shows a FastAPI detail string as it is", () => {
    expect(errorMessage(400, "Bad Request", '{"detail":"Invalid or expired verification link"}')).toBe(
      "Invalid or expired verification link",
    );
  });

  it("turns validation issues into one line per field, without the submitted input", () => {
    const body = JSON.stringify({
      detail: [
        { loc: ["body", "phone"], msg: "String should have at least 7 characters", input: "12" },
        { loc: ["body", "password"], msg: "String should have at least 8 characters", input: "secret1" },
        { loc: ["body"], msg: "Value error, Hasła nie są zgodne", input: {} },
      ],
    });

    const message = errorMessage(422, "Unprocessable Entity", body);

    expect(message).toBe(
      "phone: String should have at least 7 characters\n" +
        "password: String should have at least 8 characters\n" +
        "Hasła nie są zgodne",
    );
    expect(message).not.toContain("secret1");
  });

  it("falls back to the status for bodies that are not FastAPI errors", () => {
    expect(errorMessage(502, "Bad Gateway", "<html><body>nginx</body></html>")).toBe("502 Bad Gateway");
    expect(errorMessage(500, "", "")).toBe("500");
    expect(errorMessage(404, "Not Found", '{"detail":[]}')).toBe("404 Not Found");
  });
});

describe("apiError", () => {
  it("keeps the status next to the readable message", async () => {
    const res = new Response('{"detail":"Listing not found"}', { status: 404, statusText: "Not Found" });

    const error = await apiError(res);

    expect(error).toBeInstanceOf(ApiError);
    expect([error.status, error.message]).toEqual([404, "Listing not found"]);
  });
});
