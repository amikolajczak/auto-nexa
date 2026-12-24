import { describe, expect, it } from "vitest";
import { apiBaseUrl } from "./baseUrl";

describe("apiBaseUrl", () => {
  it("defaults to the local API when nothing is configured", () => {
    expect(apiBaseUrl(undefined)).toBe("http://localhost:8000");
  });

  it("uses the page's own origin when configured empty", () => {
    // `${base}/api/...` then becomes a relative "/api/..." request.
    expect(apiBaseUrl("")).toBe("");
  });

  it("uses a configured URL without its trailing slash", () => {
    expect(apiBaseUrl("https://api.example.com/")).toBe("https://api.example.com");
    expect(apiBaseUrl("http://localhost:18000")).toBe("http://localhost:18000");
  });
});
