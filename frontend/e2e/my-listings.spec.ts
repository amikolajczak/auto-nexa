import { API_URL, expect, newAccount, signIn, test } from "./fixtures";

function listingPayload(vin: string) {
  return {
    title: "E2E Kia Sportage 2019",
    make: "Kia",
    model: "Sportage",
    generation: "IV (2015-2021)",
    year: 2019,
    mileage: 90000,
    fuel: "petrol",
    engine_capacity_cc: 1591,
    engine_power_hp: 132,
    transmission: "manual",
    drivetrain: "fwd",
    body_type: "suv",
    price: "64000",
    vin,
    plate_number: "GD 12345",
    first_registration_date: "2019-05-01",
    first_registration_country: "Polska",
    current_registration_country: "Polska",
    vehicle_condition: "used",
    damage_status: "undamaged",
    steering: "lhd",
    seller_type: "private",
    offer_type: "sale",
    city: "Gdańsk",
    voivodeship: "pomorskie",
    description: "Created by the end-to-end tests.",
  };
}

test("an owner closes a listing and it leaves the search", async ({ page, request }) => {
  const account = await newAccount(request);
  const vin = `E2E${Date.now()}`.padEnd(17, "0").slice(0, 17);
  const created = await request.post(`${API_URL}/api/listings`, {
    data: listingPayload(vin),
    headers: { Authorization: `Bearer ${account.token}` },
  });
  expect(created.ok(), await created.text()).toBeTruthy();
  const searchByVin = async () =>
    ((await (await request.get(`${API_URL}/api/listings`, { params: { vin } })).json()) as { total: number }).total;
  expect(await searchByVin()).toBe(1);

  await signIn(page, account.token);
  await page.goto("/my-listings");
  await expect(page.getByText("1 listings")).toBeVisible();
  await expect(page.getByText("E2E Kia Sportage 2019")).toBeVisible();

  page.on("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Close" }).click();
  await expect(page.getByText("Closed", { exact: true })).toBeVisible();
  expect(await searchByVin()).toBe(0);

  await page.getByRole("button", { name: "Restore" }).click();
  await expect(page.getByText("Active", { exact: true })).toBeVisible();
  expect(await searchByVin()).toBe(1);
});
