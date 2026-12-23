import { expect, type Page } from "@playwright/test";
export async function checkEditor(page: Page, live: boolean) {
  const surface = page.locator(".zoneView canvas").first();
  await expect(surface).toBeVisible();
  const aligned = async () => {
    await expect
      .poll(() =>
        page.locator(".zoneView").evaluate((el, live) => {
          const img = el.querySelector("img");
          if (!img)
            return (
              !live &&
              Math.abs(
                el.getBoundingClientRect().width /
                  el.getBoundingClientRect().height -
                  16 / 9,
              ) < 0.01
            );
          const frame = img.getBoundingClientRect();
          const layer = el.querySelector("canvas")!.getBoundingClientRect();
          return (
            img.naturalWidth > 0 &&
            layer.width > 200 &&
            Math.abs(
              (frame.width * img.naturalHeight) / img.naturalWidth -
                frame.height,
            ) < 1 &&
            (["width", "height", "left", "top"] as const).every(
              (k) => Math.abs(frame[k] - layer[k]) < 1.5,
            )
          );
        }, live),
      )
      .toBe(true);
  };
  await aligned();
  if (live)
    for (const [x, y] of [
      [12, 16],
      [70, 16],
      [22, 75],
    ])
      await surface.click({ position: { x, y } });
  const original = await page.getByLabel("Point 1 X").inputValue();
  await page.setViewportSize({ width: 850, height: 740 });
  await aligned();
  await page.getByRole("button", { name: "Full screen" }).click();
  await expect(page.getByText("Exit full screen")).toBeVisible();
  await aligned();
  await page.getByText("Exit full screen").click();
  await page.setViewportSize({ width: 1280, height: 800 });
  await aligned();
  await expect(page.getByLabel("Point 1 X")).toHaveValue(original);
  await page.getByRole("button", { name: "Insert" }).first().click();
  await expect(page.getByLabel("Point 4 X")).toBeVisible();
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByLabel("Point 4 X")).toHaveCount(0);
  page.once("dialog", (d) => d.dismiss());
  await page.getByTitle("Live monitor").click();
  await expect(page.getByLabel("Zone name")).toHaveValue("Test corner");
  await page.getByText("Save zone").click();
  await page.getByRole("button", { name: /Test corner/ }).click();
  await expect(page.getByLabel("Point 1 X")).toHaveValue(original);
  await page.getByLabel("Zone name").fill("Revised corner");
  await page.getByLabel("Restricted", { exact: true }).uncheck();
  await page.getByText("Save zone").click();
  await page.getByRole("button", { name: /Revised corner.*PPE only/ }).click();
  page.once("dialog", (d) => d.accept());
  await page.getByText("Delete").click();
  await expect(page.getByRole("button", { name: "New zone" })).toBeVisible();
}
