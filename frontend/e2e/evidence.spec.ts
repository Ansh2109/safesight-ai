import { test, expect } from "@playwright/test";
import { execFile } from "node:child_process";
import { promisify } from "node:util";

test("separate public image analysis reaches two dashboards and survives refresh", async ({
  page,
  context,
}) => {
  test.skip(
    process.env.SS_DATASET !== "1",
    "Needs local public dataset and models",
  );
  await page.goto("/");
  await page.getByLabel("Username").fill("browser-test");
  await page.getByLabel("Password").fill("local-browser-test");
  await page.getByRole("button", { name: /Create account|Sign in/ }).click();
  await expect(page.getByText("Alerts online")).toBeVisible();
  const second = await context.newPage();
  await second.goto("/");
  await expect(second.getByText("Alerts online")).toBeVisible();
  const messages: number[] = [];
  page.on("websocket", (ws) =>
    ws.on("framereceived", (frame) => {
      const e = JSON.parse(frame.payload.toString());
      if (e.action === "confirmed")
        messages.push(Date.now() - e.created * 1000);
    }),
  );
  await page.reload();
  await expect(page.getByText("Alerts online")).toBeVisible();
  const result = await promisify(execFile)(
    ".venv/Scripts/python.exe",
    ["-m", "tests.image_check"],
    {
      cwd: "../backend",
      env: { ...process.env, SS_HOME: process.env.SS_TEST_DB },
    },
  );
  console.log(result.stdout, messages);
  for (const tab of [page, second])
    await expect(tab.locator(".notice")).toContainText("Restricted entry");
  expect(messages.length).toBeGreaterThan(0);
  await page.locator(".notice a").click();
  await expect(page.getByAltText("Confirmation snapshot")).toBeVisible();
  await expect
    .poll(() =>
      page
        .getByAltText("Confirmation snapshot")
        .evaluate((n: HTMLImageElement) => n.naturalWidth),
    )
    .toBeGreaterThan(0);
  await page.getByRole("button", { name: "Acknowledge" }).click();
  await expect(page.getByText("Acknowledged by browser-test")).toBeVisible();
  await page.getByLabel("Notes").fill("Reviewed validation image");
  await page.getByRole("button", { name: "Save review" }).click();
  await expect(page.getByText("Reviewed validation image")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Reviewed validation image")).toBeVisible();
});
