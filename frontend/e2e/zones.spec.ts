import { test, expect } from "@playwright/test";
import { checkEditor } from "./editor";
test("edit saved geometry offline, resize, undo and protect drafts", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("browser-test");
  await page.getByLabel("Password").fill("local-browser-test");
  await page.getByRole("button", { name: /Create account|Sign in/ }).click();
  await expect(page.getByText("Monitoring stopped")).toBeVisible();
  const { csrf } = await (await page.request.get("/api/v1/auth/me")).json();
  const { revision } = await (
    await page.request.get("/api/v1/settings?camera=local")
  ).json();
  const saved = await page.request.post("/api/v1/zones", {
    headers: { "x-safesight": "1", "x-csrf-token": csrf },
    data: {
      camera: "local",
      name: "Test corner",
      revision,
      points: [
        [0.1, 0.1],
        [0.3, 0.1],
        [0.1, 0.3],
      ],
    },
  });
  expect(saved.ok()).toBeTruthy();
  await page.getByTitle("Safety zones").click();
  await page.getByRole("button", { name: /Test corner/ }).click();
  await checkEditor(page, false);
  expect(
    await (await page.request.get("/api/v1/zones?camera=local")).json(),
  ).toEqual([]);
});
