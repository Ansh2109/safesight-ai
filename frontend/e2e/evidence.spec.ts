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
  const recovering = await context.newPage();
  let lost = false,
    backfill = false;
  recovering.on("response", (res) => {
    if (res.url().includes("/events?after=") && res.ok()) backfill = true;
  });
  await recovering.routeWebSocket("**/ws/events?*", (socket) => {
    const server = socket.connectToServer();
    server.onMessage((message) => {
      const item = JSON.parse(message.toString());
      if (!lost && item.action === "confirmed") {
        lost = true;
        void socket.close();
        void server.close();
      } else if (
        !lost ||
        item.cursor !== undefined ||
        item.heartbeat !== undefined
      )
        socket.send(message);
    });
  });
  await recovering.goto("/");
  await expect(recovering.getByText("Alerts online")).toBeVisible();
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
  for (const tab of [page, second, recovering])
    await expect(tab.locator(".notice")).toContainText("Restricted entry");
  expect(lost && backfill).toBe(true);
  await expect(recovering.getByText("Alerts online")).toBeVisible();
  await expect(recovering.locator(".notice")).toHaveCount(1);
  await expect(recovering.locator(".dailyMetrics")).toContainText(
    "Confirmed today1",
  );
  await recovering.close();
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
  await expect(page.getByText("Verified", { exact: true })).toBeVisible();
  await expect(page.getByText("Last observed")).toBeVisible();
  await page.getByLabel("Decision").selectOption("Insufficient visibility");
  const save = page.getByRole("button", { name: "Save review" });
  await expect(save).toBeDisabled();
  await page.getByLabel("Notes").fill("Offline review exercise");
  await save.click();
  await expect(page.getByText("Offline review exercise")).toBeVisible();
  await page.getByRole("link", { name: "All incidents" }).click();
  await page.getByLabel("disposition").selectOption("Confirmed");
  await expect(page.getByText("No matching incidents.")).toBeVisible();
  await page.getByLabel("disposition").selectOption("Insufficient visibility");
  await page
    .getByRole("combobox", { name: "Zone", exact: true })
    .selectOption({ label: "Validation frame" }, { timeout: 6000 });
  await expect(page.locator("a.case").first()).toContainText(
    "Validation frame",
  );
  await page.getByLabel("Through (IST)").fill("2000-01-01");
  await expect(page.getByText("No matching incidents.")).toBeVisible();
  await page.getByLabel("Through (IST)").clear();
  await page.locator("a.case").first().click();
  await page.getByLabel("Decision").selectOption("Close");
  await page.getByLabel("Notes").fill("Closed after manual review");
  await save.click();
  await expect(page.getByText("Closed by operator")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Closed after manual review")).toBeVisible();
});
