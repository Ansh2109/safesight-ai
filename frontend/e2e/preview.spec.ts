import { test, expect, type Page } from "@playwright/test";

async function samples(page: Page) {
  const view = page.getByAltText("Live webcam");
  await expect(view).toBeVisible({ timeout: 20000 });
  return view.evaluate(async (img: HTMLImageElement) => {
    const canvas = document.createElement("canvas");
    canvas.width = 96;
    canvas.height = 54;
    const ctx = canvas.getContext("2d", { willReadFrequently: true })!;
    const unique = new Set<number>();
    for (let i = 0; i < 15; i++) {
      await new Promise((resolve) => setTimeout(resolve, 180));
      if (!img.naturalWidth) continue;
      ctx.drawImage(img, 0, 0, 96, 54);
      unique.add(
        ctx
          .getImageData(0, 0, 96, 54)
          .data.reduce((h, v) => Math.imul(h ^ v, 16777619), 2166136261),
      );
    }
    return {
      width: img.naturalWidth,
      height: img.naturalHeight,
      distinct: unique.size,
    };
  });
}

test("two Chrome viewers share one preview, stop, and reopen the webcam", async ({
  page,
  browser,
}) => {
  test.skip(process.env.SS_CAMERA !== "1", "Requires explicit hardware test");
  const second = await browser.newContext({ baseURL: "http://127.0.0.1:8019" });
  const viewer = await second.newPage();
  const status = async () =>
    (await page.request.get("/api/v1/cameras/local")).json();
  const action = async (name: string) =>
    page.evaluate(async (name) => {
      const u = await (await fetch("/api/v1/auth/me")).json();
      const r = await fetch("/api/v1/cameras/local/" + name, {
        method: "POST",
        headers: { "x-safesight": "1", "x-csrf-token": u.csrf },
      });
      return { status: r.status, body: await r.json() };
    }, name);
  for (const p of [page, viewer]) {
    await p.goto("/");
    await p.getByLabel("Username").fill("browser-test");
    await p.getByLabel("Password").fill("local-browser-test");
    await p.getByRole("button", { name: /Create account|Sign in/ }).click();
    await expect(p.getByText("Monitoring stopped")).toBeVisible();
  }
  try {
    await page.getByRole("button", { name: "Preview only" }).click();
    const both = await Promise.all([samples(page), samples(viewer)]);
    console.log("Two independent browser sessions", both);
    for (const s of both) {
      expect(s.distinct).toBeGreaterThan(2);
      expect(s.width).toBeGreaterThan(200);
    }
    await expect.poll(async () => (await status()).viewers).toBe(2);
    const initial = await status();
    console.log(
      "Driver / rate / open streams",
      initial.capture_backend,
      initial.capture_fps,
      initial.viewers,
    );
    expect(initial.ai.state).toBe("Off");
    const duplicate = await action("start?analyze=false");
    expect(duplicate.status).toBe(200);
    expect(duplicate.body.session).toBe(initial.session);
    expect((await action("start?analyze=true")).status).toBe(409);
    await viewer.close();
    await expect.poll(async () => (await status()).viewers).toBe(1);
    // A tab can close faster than the next camera exposure.
    await expect
      .poll(async () => (await status()).frames)
      .toBeGreaterThan(initial.frames);
    await page.getByRole("button", { name: "Stop preview" }).click();
    await expect(page.getByText("Monitoring stopped")).toBeVisible();
    expect(
      (await page.request.get("/api/v1/cameras/local/snapshot")).status(),
    ).toBe(409);
    await page.getByRole("button", { name: "Preview only" }).click();
    const again = await samples(page);
    const resumed = await status();
    console.log(
      "Reopened stream health",
      resumed.state,
      resumed.frames,
      resumed.viewers,
      again,
    );
    expect(resumed.viewers).toBe(1);
    expect(again.distinct).toBeGreaterThan(2);
    expect(resumed.session).not.toBe(initial.session);
    expect(resumed.ai.state).toBe("Off");
    console.log("Webcam reopened", again);
    await page.getByTitle("Safety zones").click();
    await expect(page.getByAltText("Zone preview")).toBeVisible();
    await expect.poll(async () => (await status()).viewers).toBe(1);
    await page.getByTitle("Cameras").click();
    await expect.poll(async () => (await status()).viewers).toBe(0);
    await page.getByTitle("Live monitor").click();
    await expect.poll(async () => (await status()).viewers).toBe(1);
    console.log(
      "Zone editor / camera list / live monitor connections: 1 / 0 / 1",
    );
  } finally {
    await second.close();
    expect((await action("stop")).status).toBe(200);
    await expect(page.getByText("Monitoring stopped")).toBeVisible();
    expect((await status()).session).toBeNull();
  }
});
