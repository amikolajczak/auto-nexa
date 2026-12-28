import { expect, test } from "./fixtures";

test.use({ viewport: { width: 390, height: 844 } });

test("on a phone the header fits, the menu opens and the copilot starts minimised", async ({ page }) => {
  await page.goto("/");

  // Nothing sticks out sideways.
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);

  // The copilot would cover the listings, so only its button shows until it is opened.
  await expect(page.getByRole("complementary", { name: "Copilot" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Copilot" })).toBeVisible();

  // The links are folded into a menu that fits the screen and closes after a choice.
  const menu = page.getByRole("button", { name: "Menu" });
  await menu.click();
  const login = page.locator("#mobile-menu").getByRole("link", { name: "Log in" });
  await expect(login).toBeInViewport({ ratio: 1 });
  await login.click();
  await expect(page).toHaveURL(/\/login/);
  await expect(page.locator("#mobile-menu")).toHaveCount(0);
});
