import { API_URL, expect, newAccount, signIn, test, uniqueVin } from "./fixtures";

// A valid 1x1 PNG: the API checks the image type from its bytes.
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==",
  "base64",
);

const escapeRegExp = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

test("a car described to the copilot is published through the sell form", async ({ page, request }) => {
  const account = await newAccount(request);
  const vin = uniqueVin();
  await signIn(page, account.token);
  await page.goto("/");

  // The copilot extracts the stated facts and opens the form with them filled in.
  const panel = page.getByRole("complementary", { name: "Copilot" });
  if (!(await panel.isVisible())) await page.getByRole("button", { name: "Open Copilot" }).click();
  await panel.getByPlaceholder("Message the copilot…").fill("Selling a Seat Leon 2015, 150000 km, diesel, 39000 PLN");
  await panel.getByRole("button", { name: "Send" }).click();
  await expect(page).toHaveURL(/\/sell$/);

  const form = page.getByRole("main");
  await expect(form.getByRole("heading", { name: "New listing" })).toBeVisible();
  // Each field is a <label> holding its caption and the control. The label's text also holds a
  // select's options, so match the caption itself.
  const field = (caption: string) =>
    form
      .locator("label", { has: page.locator("span", { hasText: new RegExp(`^${escapeRegExp(caption)}$`) }) })
      .locator("input, select, textarea");
  await expect(field("Make")).toHaveValue("Seat");
  await expect(field("Model")).toHaveValue("Leon");
  await expect(field("Year")).toHaveValue("2015");
  await expect(field("Mileage (km)")).toHaveValue("150000");
  await expect(field("Fuel")).toHaveValue("diesel");
  await expect(field("Price (PLN)")).toHaveValue("39000");

  // The rest by hand, as a seller would.
  await field("Title").fill("Seat Leon 2.0 TDI, e2e");
  await field("Generation").selectOption({ index: 1 });
  await field("Body").selectOption("hatchback");
  await field("Capacity (cc)").fill("1968");
  await field("Power (HP)").fill("150");
  await field("Gearbox").selectOption("manual");
  await field("Drivetrain").selectOption("fwd");
  await field("VIN").fill(vin);
  await field("First registration date").fill("2015-03-01");
  await field("First registration country").selectOption("Polska");
  await field("Current registration country").selectOption("Polska");
  await field("New / used").selectOption("used");
  await field("Damage status").selectOption("undamaged");
  await field("Steering").selectOption("lhd");
  await field("Offer type").selectOption("sale");
  await field("Seller type").selectOption("private");
  await field("City").fill("Poznań");
  await field("Voivodeship").selectOption("wielkopolskie");
  await field("Description").fill("Published by the end-to-end tests.");
  await form.locator('input[type="file"]').setInputFiles({ name: "front.png", mimeType: "image/png", buffer: PNG });

  await form.getByRole("button", { name: "Publish listing" }).click();

  await expect(page).toHaveURL(/\/listings\/\d+$/);
  await expect(page.getByRole("heading", { name: "Seat Leon 2.0 TDI, e2e" })).toBeVisible();
  const found = await request.get(`${API_URL}/api/listings`, { params: { vin } });
  const body = (await found.json()) as { total: number; items: { images: unknown[] }[] };
  expect(body.total).toBe(1);
  expect(body.items[0].images).toHaveLength(1);
});
