import { test, expect } from "@playwright/test";
test("admin, camera configuration, rules and alert socket", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await page.getByLabel("Username").fill("browser-test");
  await page.getByLabel("Password").fill("local-browser-test");
  await page.getByRole("button", { name: /Create account|Sign in/ }).click();
  await expect(page.getByText("Alerts online")).toBeVisible();
  await expect(page.getByText("Monitoring stopped")).toBeVisible();
  await page.screenshot({ path: "../.cache/dashboard.png", fullPage: true });
  await page.getByTitle("Enable alert sound").click();
  await page.getByLabel("Alert volume").fill("25");
  await expect(page.getByLabel("Alert volume")).toHaveValue("25");
  await page.getByTitle("Mute alerts").click();
  await expect(page.getByLabel("Alert volume")).toHaveCount(0);
  await page.getByTitle("Cameras").click();
  await page.getByText("Add camera").click();
  await page.getByLabel("name").fill("USB test");
  await page.getByLabel("location").fill("Bench");
  await page.getByLabel("Device index").fill("9");
  await page.getByText("Save camera").click();
  await expect(page.getByText("USB test")).toBeVisible();
  page.once("dialog", (d) => d.accept());
  await page.getByText("Archive").last().click();
  await expect(page.getByText("USB test")).toHaveCount(0);
  await page.getByTitle("Safety zones").click();
  await page.getByLabel("Detection sensitivity").selectOption("sensitive");
  await expect(page.getByLabel(/PPE confidence/)).toHaveCount(0);
  await page.getByLabel(/Confirmation/).fill("1.6");
  await page.getByLabel(/Reminder interval/).fill("30");
  await page.getByText("Apply rules").click();
  await expect(page.getByText("Apply rules")).toHaveCount(0);
  await page.reload();
  await expect(page.getByLabel(/Confirmation/)).toHaveValue("1.6");
  await expect(page.getByLabel(/Reminder interval/)).toHaveValue("30");
  await page.getByLabel(/Reminder interval/).fill("0");
  await expect(page.getByLabel("Detection sensitivity")).toHaveValue(
    "sensitive",
  );
  await page.getByLabel("Detection sensitivity").selectOption("manual");
  await expect(page.getByLabel(/PPE confidence/)).toHaveValue("0.45");
  // Leave the new default active for the full-suite physical camera check.
  await page.getByLabel("Detection sensitivity").selectOption("balanced");
  await page.getByText("Apply rules").click();
  await expect(page.getByText("Apply rules")).toHaveCount(0);
  await page.getByTitle("Incident center").click();
  await expect(page.getByText("No matching incidents.")).toBeVisible();
  await page.getByTitle("Analytics").click();
  await expect(page.getByText("PPE coverage")).toBeVisible();
  await expect(page.getByText(/Server memory .* CPU [0-9.]+%/)).toBeVisible();
  for (const format of ["CSV", "PDF"]) {
    const file = page.waitForEvent("download");
    await page.getByText(format, { exact: true }).click();
    expect((await file).suggestedFilename()).toBe(
      "safesight." + format.toLowerCase(),
    );
  }
  await page.getByTitle("Sign out").click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  expect(errors).toEqual([]);
});
