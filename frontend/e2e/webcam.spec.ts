import { test, expect } from "@playwright/test";
test("real webcam changes in React and releases on stop", async ({ page }) => {
  test.skip(
    process.env.SS_CAMERA !== "1",
    "Requires explicit local webcam opt-in",
  );
  await page.goto("/");
  await page.getByLabel("Username").fill("browser-test");
  await page.getByLabel("Password").fill("local-browser-test");
  await page.getByRole("button", { name: /Create account|Sign in/ }).click();
  await page.getByRole("button", { name: "Start monitoring" }).click();
  try {
    const img = page.getByAltText("Live webcam");
    await expect(img).toBeVisible({ timeout: 20000 });
    const stats = await img.evaluate(async (node: HTMLImageElement) => {
      const canvas = document.createElement("canvas");
      canvas.width = 80;
      canvas.height = 45;
      const ctx = canvas.getContext("2d", { willReadFrequently: true })!,
        samples = new Set<number>();
      for (let i = 0; i < 20; i++) {
        await new Promise((r) => setTimeout(r, 150));
        if (!node.naturalWidth) continue;
        ctx.drawImage(node, 0, 0, 80, 45);
        samples.add(
          ctx
            .getImageData(0, 0, 80, 45)
            .data.reduce((h, v) => Math.imul(h ^ v, 16777619), 2166136261),
        );
      }
      return {
        width: node.naturalWidth,
        height: node.naturalHeight,
        distinct: samples.size,
      };
    });
    console.log("Browser decoded frames", stats);
    expect(stats.distinct).toBeGreaterThan(2);
    expect(stats.width).toBeGreaterThan(200);
    const status = async () =>
      (await page.request.get("/api/v1/cameras/local")).json();
    if (process.env.SS_ANALYSIS === "1") {
      await expect
        .poll(async () => (await status()).ai?.state, { timeout: 55000 })
        .toBe("Running");
      await page.waitForTimeout(4200);
      const c = await status();
      console.log(
        "Live pipeline",
        c.state,
        c.capture_fps,
        c.age_ms,
        c.ai.state,
        c.ai.device,
        c.ai.inference_ms,
        c.ai.analysis_fps,
        c.ai.frame,
        c.ai.workers?.length,
      );
      expect(c.ai.analysis_fps).toBeGreaterThan(0);
      expect(c.ai.device).toContain("4060");
      await page.getByTitle("Safety zones").click();
      await page.getByText("New zone").click();
      await page.getByLabel("Zone name").fill("Test corner");
      const surface = page.locator(".zoneView canvas").first();
      await expect(surface).toBeVisible();
      for (const [x, y] of [
        [12, 16],
        [70, 16],
        [22, 75],
      ])
        await surface.click({ position: { x, y } });
      await page.getByText("Save zone").click();
      await page.getByRole("button", { name: /Test corner/ }).click();
      page.once("dialog", (d) => d.accept());
      await page.getByText("Delete").click();
      await expect(page.getByText("New zone")).toBeVisible();
      await page.getByTitle("Live monitor").click();
    }
  } finally {
    if (page.url().includes("zones"))
      await page.getByTitle("Live monitor").click();
    await page.getByText("Stop monitoring").click({ timeout: 7000 });
    await expect(page.getByText("Monitoring stopped")).toBeVisible();
  }
});
