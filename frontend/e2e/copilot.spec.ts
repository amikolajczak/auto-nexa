import { type Page } from "@playwright/test";
import { DEMO_USER, apiLogin, expect, signIn, test } from "./fixtures";

async function openCopilot(page: Page) {
  const panel = page.getByRole("complementary", { name: "Copilot" });
  if (!(await panel.isVisible())) await page.getByRole("button", { name: "Open Copilot" }).click();
  await expect(panel).toBeVisible();
  return panel;
}

async function ask(page: Page, message: string) {
  const panel = await openCopilot(page);
  await panel.getByPlaceholder("Message the copilot…").fill(message);
  await panel.getByRole("button", { name: "Send" }).click();
  return panel;
}

test("the copilot asks signed-out users to log in", async ({ page }) => {
  await page.goto("/");
  const panel = await openCopilot(page);

  await expect(panel.getByText(/You need to be logged in to use the copilot/)).toBeVisible();
});

test.describe("signed in", () => {
  test.beforeEach(async ({ page, request }) => {
    await signIn(page, await apiLogin(request, DEMO_USER.email, DEMO_USER.password));
  });

  test("a buy request sets the search filters", async ({ page }) => {
    await page.goto("/");

    const panel = await ask(page, "Looking to buy petrol, up to 100k, from 2020");

    await expect(panel.getByText("Filters applied.")).toBeVisible();
    // Seeded petrol cars from 2020 under 100 000 PLN: Golf, Octavia and Yaris.
    await expect(page.getByText("3 active listings")).toBeVisible();
    await expect(page.getByPlaceholder("Year from")).toHaveValue("2020");
  });

  test("a follow-up refines the search instead of replacing it", async ({ page }) => {
    await page.goto("/");
    const panel = await ask(page, "Looking to buy petrol, up to 100k, from 2020");
    await expect(page.getByText("3 active listings")).toBeVisible();

    await ask(page, "Looking to buy something up to 50k");

    await expect(panel.getByText("Filters applied.")).toHaveCount(2);
    await expect(page.getByPlaceholder("Price to")).toHaveValue("50000");
    // Stated earlier and not changed: still part of the search.
    await expect(page.getByPlaceholder("Year from")).toHaveValue("2020");
  });

  test("a question is answered from the knowledge base with its source", async ({ page }) => {
    await page.goto("/");

    const panel = await ask(page, "How long can I edit a listing after publishing it?");

    await expect(panel.getByText(/30 days/).first()).toBeVisible();
    await expect(panel.locator("li", { hasText: "[1]" }).first()).toBeVisible();
  });
});
