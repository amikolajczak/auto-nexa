import { expect, test } from "./fixtures";

test("filters narrow the search and a listing opens", async ({ page }) => {
  await page.goto("/");
  const make = page.locator("select", { has: page.locator("option", { hasText: /^Make$/ }) });
  const model = page.locator("select", { has: page.locator("option", { hasText: /^Model$/ }) });
  await expect(model).toBeDisabled();

  await make.selectOption("Toyota");
  await expect(page.getByText("2 active listings")).toBeVisible();
  // The model list belongs to the chosen make only.
  await expect(model.locator("option", { hasText: /^Yaris$/ })).toHaveCount(1);
  await expect(model.locator("option", { hasText: /^Golf$/ })).toHaveCount(0);

  await model.selectOption("Yaris");
  await expect(page.getByText("1 active listings")).toBeVisible();

  await page.getByRole("link", { name: /Toyota Yaris/ }).click();
  await expect(page).toHaveURL(/\/listings\/\d+$/);
  await expect(page.getByRole("heading", { name: /Toyota Yaris/ })).toBeVisible();
});
