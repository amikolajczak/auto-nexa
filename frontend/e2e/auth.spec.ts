import { DEMO_USER, expect, test } from "./fixtures";

test("a new user signs up and logs in", async ({ page }) => {
  const email = `e2e-signup-${Date.now()}@autonexa.dev`;
  const password = "e2e-password-1";

  await page.goto("/register");
  await page.getByPlaceholder("First name").fill("E2E");
  await page.getByPlaceholder("Last name").fill("Tester");
  await page.getByPlaceholder("Email").fill(email);
  await page.getByPlaceholder("Phone number").fill("+48 600 100 200");
  await page.getByPlaceholder("Password (min. 8 characters)").fill(password);
  await page.getByPlaceholder("Confirm password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText(email)).toBeVisible();

  await page.goto("/login");
  await page.getByPlaceholder("Email").fill(email);
  await page.getByPlaceholder("Password").fill(password);
  await page.getByRole("button", { name: "Log in" }).click();

  await expect(page.getByRole("button", { name: "Log out" })).toBeVisible();
});

test("the login form starts empty: no account's credentials are shipped in the page", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByPlaceholder("Email")).toHaveValue("");
  await expect(page.getByPlaceholder("Password")).toHaveValue("");
});

test("a wrong password shows a readable message, not the API's JSON", async ({ page }) => {
  await page.goto("/login");
  await page.getByPlaceholder("Email").fill("demo@example.com");
  await page.getByPlaceholder("Password").fill("not-the-password");
  await page.getByRole("button", { name: "Log in" }).click();

  await expect(page.getByText("Wrong email or password.", { exact: true })).toBeVisible();
  await expect(page.getByText(/"detail"/)).toHaveCount(0);
});

test("an invalid verification link says so", async ({ page }) => {
  await page.goto("/verify-email?token=not-a-real-token");

  await expect(
    page.getByText("This verification link is invalid or has already been used.", { exact: true }),
  ).toBeVisible();
});

test("API errors are shown in the UI language", async ({ page }) => {
  // Runs after the fixture's English init script, so the Polish UI wins.
  await page.addInitScript(() => localStorage.setItem("ac_lang", "pl"));
  await page.goto("/login");
  await page.locator('input[type="email"]').fill("demo@example.com");
  await page.locator('input[type="password"]').fill("not-the-password");
  await page.getByRole("button", { name: "Zaloguj" }).click();

  await expect(page.getByText("Nieprawidłowy e-mail lub hasło.", { exact: true })).toBeVisible();
});

test("a password reset is requested in the UI language, so the email is written in it", async ({ page }) => {
  await page.goto("/forgot-password");
  await page.getByPlaceholder("Email").fill(DEMO_USER.email);
  const request = page.waitForRequest((req) => req.url().endsWith("/api/auth/forgot-password"));
  await page.getByRole("button", { name: "Send link" }).click();

  expect((await request).postDataJSON()).toEqual({ email: DEMO_USER.email, language: "en" });
  await expect(page.getByText("If the account exists, we sent a password reset link.")).toBeVisible();
});
