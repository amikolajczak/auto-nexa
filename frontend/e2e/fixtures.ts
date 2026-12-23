import { test as base, expect, type APIRequestContext, type Page } from "@playwright/test";

export const API_URL = process.env.E2E_API_URL ?? "http://localhost:18000";

/** Seeded by scripts/seed.py: owns the ten demo listings. */
export const DEMO_USER = { email: "demo@example.com", password: "demo12345" };

/** A VIN no other listing has: 17 characters, none of the letters I, O or Q. */
export function uniqueVin(): string {
  return `E2E${Date.now()}${Math.floor(Math.random() * 10)}`.padEnd(17, "0").slice(0, 17);
}

export type Account = { email: string; password: string; token: string };

/** A fresh, verified account (the e2e stack runs in demo mode), created through the API. */
export async function newAccount(request: APIRequestContext): Promise<Account> {
  const email = `e2e-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@autonexa.dev`;
  const password = "e2e-password-1";
  const registered = await request.post(`${API_URL}/api/auth/register`, {
    data: {
      first_name: "E2E",
      last_name: "Tester",
      email,
      phone: "+48 600 100 200",
      password,
      password_confirm: password,
    },
  });
  expect(registered.ok(), await registered.text()).toBeTruthy();
  return { email, password, token: await apiLogin(request, email, password) };
}

export async function apiLogin(request: APIRequestContext, email: string, password: string): Promise<string> {
  const res = await request.post(`${API_URL}/api/auth/login`, { data: { email, password } });
  expect(res.ok(), await res.text()).toBeTruthy();
  return ((await res.json()) as { access_token: string }).access_token;
}

/** Signs the page in by storing the token where the app keeps it (state/AuthProvider). */
export async function signIn(page: Page, token: string): Promise<void> {
  await page.addInitScript((value) => localStorage.setItem("ac_token", value), token);
}

/** Every test runs with the English UI and a clean copilot session. */
export const test = base.extend({
  page: async ({ page }, use) => {
    await page.addInitScript(() => localStorage.setItem("ac_lang", "en"));
    await use(page);
  },
});

export { expect };
