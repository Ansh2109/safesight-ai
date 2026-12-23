import { checkEditor } from "./editor";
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
      const observed: number[] = [];
      const captured: number[] = [];
      const frames = new Set<number>();
      for (let n = 0; n < 20; n++) {
        await page.waitForTimeout(300);
        const sample = await status();
        if (sample.ai?.state === "Running" && !frames.has(sample.ai.frame)) {
          frames.add(sample.ai.frame);
          observed.push(sample.ai.inference_ms);
          captured.push(sample.ai.processed_ms);
        }
      }
      const percentiles = (values: number[]) => {
        const sorted = values.slice().sort((a, b) => a - b);
        return [0.5, 0.95].map(
          (fraction) => sorted[Math.ceil(sorted.length * fraction) - 1],
        );
      };
      console.log(
        "Unique analysis samples",
        frames.size,
        "inference p50/p95 ms",
        percentiles(observed),
        "capture to JPEG p50/p95 ms",
        percentiles(captured),
      );
      expect(frames.size).toBeGreaterThan(2);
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
      expect(c.ai.provider).toBe("CUDA");
      const startFrame = c.ai.frame;
      const measured = await img.evaluate(async (node: HTMLImageElement) => {
        const canvas = document.createElement("canvas");
        canvas.width = 80;
        canvas.height = 45;
        const ctx = canvas.getContext("2d", { willReadFrequently: true })!;
        const seen = new Set<number>(),
          start = performance.now();
        while (performance.now() - start < 5000) {
          await new Promise((resolve) => requestAnimationFrame(resolve));
          ctx.drawImage(node, 0, 0, 80, 45);
          seen.add(
            ctx
              .getImageData(0, 0, 80, 45)
              .data.reduce((h, v) => Math.imul(h ^ v, 16777619), 2166136261),
          );
        }
        return {
          distinct: seen.size,
          fps: ((seen.size - 1) * 1000) / (performance.now() - start),
        };
      });
      expect((await status()).ai.frame).toBeGreaterThan(startFrame);
      expect(measured.distinct).toBeGreaterThan(5);
      const display = page.getByTestId("display-rate");
      await expect(display).toHaveText(/\d+.* fps/);
      expect(c.ai.mean_inference_ms).toBeGreaterThan(0);
      console.log(
        "Dashboard display",
        await display.innerText(),
        "repeated buffers suppressed",
        c.duplicates,
      );
      console.log(
        "Five-second browser canvas sample",
        measured,
        c.capture_backend,
      );
      await expect(
        page.getByText(
          c.ai.profile === "balanced" ? "Balanced" : "Single threshold",
          { exact: true },
        ),
      ).toBeVisible();
      await page.getByTitle("Safety zones").click();
      await page.getByText("New zone").click();
      await page.getByLabel("Zone name").fill("Test corner");
      await checkEditor(page, true);
      await page.getByTitle("Live monitor").click();
      await expect.poll(async () => (await status()).viewers).toBe(1);
    }
  } finally {
    page.on("dialog", (d) => d.accept());
    if (page.url().includes("zones"))
      await page.getByTitle("Live monitor").click();
    await page.getByText("Stop monitoring").click({ timeout: 7000 });
    await expect(page.getByText("Monitoring stopped")).toBeVisible();
  }
});
