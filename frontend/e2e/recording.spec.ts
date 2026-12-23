import { test, expect } from "@playwright/test";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import path from "node:path";

test("import, preview, analyze, finish and review a local recording separately from live activity", async ({
  page,
}) => {
  test.skip(
    process.env.SS_MOTION !== "1",
    "Requires the public street video, FFmpeg and models",
  );
  const clip = path.join(process.env.SS_TEST_DB!, "sample.mp4");
  await promisify(execFile)(
    "ffmpeg",
    [
      "-v",
      "error",
      "-y",
      "-i",
      "../.cache/street.webm",
      "-t",
      "7",
      "-an",
      "-vf",
      "scale=640:360",
      "-c:v",
      "libx264",
      "-preset",
      "veryfast",
      clip,
    ],
    { windowsHide: true },
  );
  await page.goto("/");
  await page.getByLabel("Username").fill("browser-test");
  await page.getByLabel("Password").fill("local-browser-test");
  await page.getByRole("button", { name: /Create account|Sign in/ }).click();
  await expect(page.getByText("Alerts online")).toBeVisible();
  const read = async (route: string) => {
    const response = await page.request.get("/api/v1" + route);
    expect(response.ok()).toBeTruthy();
    return response.json();
  };
  const before = await read("/analytics/overview");
  await page.getByTitle("Cameras").click();
  await page.getByText("Add camera").click();
  await page.getByLabel("Source type").selectOption("rtsp");
  await expect(page.getByText(/H.264 over TCP/)).toBeVisible();
  await page.getByLabel("Source type").selectOption("http");
  await expect(page.getByText(/mobile stream/)).toBeVisible();
  await page.getByLabel("Source type").selectOption("file");
  await page.getByLabel("name").fill("Public clip");
  await page.getByLabel("location").fill("Playback lab");
  await page.screenshot({
    path: "../.cache/recording-form.png",
    fullPage: true,
  });
  await page.getByLabel("Video file").setInputFiles(clip);
  await page.getByText("Save camera").click();
  const card = page.locator("article").filter({ hasText: "Public clip" });
  await expect(card).toBeVisible({ timeout: 10000 });
  await card.getByText("Open monitor").click();
  await expect(page.getByText("Recording review")).toBeVisible();
  await page.getByText("Preview only", { exact: true }).click();
  const visual = page.getByAltText("Recording playback");
  await expect
    .poll(() => visual.evaluate((img: HTMLImageElement) => img.naturalWidth))
    .toBeGreaterThan(0);
  await page.getByText("Stop preview").click();
  await expect(visual).toHaveCount(0);
  const camera = await page.getByLabel("Camera", { exact: true }).inputValue();
  const { csrf } = await read("/auth/me");
  const saved = await page.request.post("/api/v1/zones", {
    headers: { "x-safesight": "1", "x-csrf-token": csrf },
    data: {
      camera,
      revision: 0,
      name: "Playback perimeter",
      points: [
        [0.01, 0.01],
        [0.99, 0.01],
        [0.99, 0.99],
        [0.01, 0.99],
      ],
      required: [],
    },
  });
  expect(saved.ok()).toBeTruthy();
  const status = () => read("/cameras/" + camera);
  await page.getByText("Analyze recording").click();
  await expect
    .poll(async () => (await status()).ai?.state, {
      timeout: 50000,
      intervals: [300],
    })
    .toBe("Running");
  await expect(visual).toBeVisible();
  await expect
    .poll(async () => (await status()).media_time, {
      timeout: 6000,
      intervals: [200],
    })
    .toBeGreaterThan(3);
  const run = await status();
  console.log(
    "Playback capture / analysis fps",
    run.capture_fps,
    run.ai.analysis_fps,
  );
  console.log(
    "Real recording analysis",
    run.ai.device,
    run.ai.profile,
    run.capture_backend,
  );
  await expect(page.getByText("Playback complete")).toBeVisible({
    timeout: 16000,
  });
  const end = await status();
  expect(end.session).toBeNull();
  expect(end.media_time).toBeGreaterThan(6);
  const report = await page.request.get("/api/v1/reports/csv?camera=" + camera);
  expect(report.ok()).toBeTruthy();
  expect(await report.text()).toContain(",file,");
  const liveReport = await page.request.get("/api/v1/reports/csv");
  expect(liveReport.ok()).toBeTruthy();
  expect(await liveReport.text()).not.toContain(",file,");
  const incidents = await read("/incidents?camera=" + camera);
  expect(incidents.length).toBeGreaterThan(0);
  expect(
    incidents.some(
      (c: { category: string }) => c.category === "Restricted entry",
    ),
  ).toBeTruthy();
  for (const c of incidents) {
    expect(c.source).toBe("file");
    // A person already inside on frame 1 is an immediate entry at 0 seconds.
    expect(c.media_time).toBeGreaterThanOrEqual(0);
    if (c.frame > 1) expect(c.media_time).toBeGreaterThan(0);
    expect(c.media_time).toBeLessThanOrEqual(7);
    expect(c.state).not.toBe("ACTIVE");
    expect(c.evidence).toBeTruthy();
  }
  const after = await read("/analytics/overview");
  for (const key of ["total", "good", "bad", "unknown", "active"])
    expect(after[key]).toEqual(before[key]);
  expect((await read("/analytics/overview?camera=" + camera)).total).toBe(
    incidents.length,
  );
  await page.getByTitle("Incident center").click();
  const item = page
    .locator("a.case")
    .filter({ hasText: /Recording at .* s/ })
    .first();
  await item.click();
  await expect(
    page.getByText(/Recording at .* s.*Public clip/).first(),
  ).toBeVisible();
  console.log(
    "Playback incidents with timestamps",
    incidents.length,
    "Live incident total unchanged",
    before.total,
  );
});
