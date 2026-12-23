import { chromium } from "@playwright/test";
import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import { writeFile } from "node:fs/promises";
import path from "node:path";
import { setTimeout as sleep } from "node:timers/promises";

const home = path.resolve("../.cache/guided-" + Date.now()),
  url = "http://127.0.0.1:8019";
const checkOnly = process.argv.includes("--check");
console.log("Isolated check:", home);
const server = spawn(
  ".venv/Scripts/python.exe",
  [
    "-m",
    "uvicorn",
    "app.main:app",
    "--host",
    "127.0.0.1",
    "--port",
    "8019",
    "--log-level",
    "warning",
  ],
  {
    cwd: "../backend",
    windowsHide: true,
    env: { ...process.env, SS_HOME: home },
  },
);
server.stderr.on("data", (b) => console.error(b.toString().slice(-350)));
let browser, context, csrf;
async function request(route, body) {
  const r = await context.request.fetch(url + "/api/v1" + route, {
    method: body ? "POST" : "GET",
    headers: { "x-safesight": "1", "x-csrf-token": csrf ?? "" },
    data: body,
  });
  if (!r.ok()) throw Error(route + " " + r.status());
  return r.json();
}
async function runGuide() {
  for (let i = 0; i < 80; i++) {
    await sleep(250);
    if (server.exitCode !== null) throw Error("Test server exited");
    if (
      await fetch(url + "/api/v1/system/health")
        .then((r) => r.ok)
        .catch(() => false)
    )
      break;
  }
  browser = await chromium.launch({
    channel: "chrome",
    headless: checkOnly,
    args: ["--start-maximized"],
  });
  context = await browser.newContext({ viewport: null });
  const page = await context.newPage();
  await page.goto(url);
  const u = await request("/auth/setup", {
    login: "guided-check",
    password: randomUUID(),
  });
  csrf = u.csrf;
  await request("/zones", {
    camera: "local",
    revision: 0,
    name: "Test area",
    points: [
      [0.61, 0.3],
      [0.995, 0.3],
      [0.995, 0.995],
      [0.61, 0.995],
    ],
    priority: 2,
    restricted: true,
  });
  await page.reload();
  await page.getByRole("button", { name: "Start monitoring" }).waitFor();
  await page.evaluate(() => {
    const panel = document.createElement("div");
    panel.id = "guide";
    panel.style =
      "position:fixed;inset:0;display:grid;place-content:center;background:#071526ed;color:#eff6ff;text-align:center;z-index:500;padding:24px;font:20px system-ui";
    panel.innerHTML =
      '<h1>Guided webcam check</h1><p style="margin:18px auto;max-width:750px">Use a safe indoor space with no work hazards. Have a hardhat and vest ready. Only include people who agree to the check.<br/>Stand on the left with your head and feet in view. Follow each timer.<br/>Incident images may be saved locally. Close Chrome to stop.</p><label style="margin-bottom:20px"><input type="checkbox" id="pair"> Include a second consenting participant at the end</label><button id="begin" style="background:#1769e0;color:white;padding:16px;border-radius:10px">Begin camera check</button>';
    document.body.append(panel);
    panel.querySelector("button").onclick = () => {
      panel.dataset.pair = panel.querySelector("#pair").checked ? "yes" : "no";
      panel.style =
        "background:#133e74;color:white;text-align:center;padding:12px;font:bold 22px system-ui;position:sticky;top:0;z-index:500";
      panel.textContent = "Starting camera…";
      document.body.prepend(panel);
      panel.dataset.started = "yes";
    };
  });
  if (checkOnly) {
    await page.getByRole("checkbox", { name: /second consenting/ }).check();
    await page
      .getByRole("button", { name: "Begin camera check" })
      .waitFor({ timeout: 5000 });
    if ((await request("/cameras/local")).session)
      throw Error("Camera unexpectedly active");
    console.log("Guided landing screen OK. No active capture.");
    return;
  }
  console.log("WAITING FOR BEGIN");
  await page.waitForSelector("#guide[data-started=yes]", { timeout: 0 });
  await page.getByRole("button", { name: "Start monitoring" }).click();
  async function banner(text) {
    await page.locator("#guide").evaluate((e, s) => (e.textContent = s), text);
  }
  let ready = false;
  for (let i = 0; i < 45; i++) {
    const c = await request("/cameras/local");
    if (i > 1 && !c.session) throw Error("Stopped by operator");
    if (c.ai?.state === "Running") {
      ready = true;
      break;
    }
    await banner(
      "Stand on the left of the preview. Show feet and head. " +
        (c.message || c.ai?.state || c.state),
    );
    await sleep(1000);
  }
  if (!ready)
    throw Error(
      "Analysis did not start. Check camera access, lighting and model status. No stages were scored.",
    );
  const stages = [
    [
      "No PPE",
      20,
      "Start without gear. Face the camera on the left. Show head and feet.",
    ],
    [
      "Held helmet",
      16,
      "Hold the hardhat at chest height without wearing it. Keep your head in view.",
    ],
    ["Helmet", 20, "Put on the hardhat only. Stay left of the orange zone."],
    ["Vest", 25, "Take off the hardhat. Put on the safety vest only."],
    ["Both", 22, "Wear both hardhat and vest. Stay left."],
    [
      "Entry",
      18,
      "Move your feet inside the orange test area on the right. Keep both items on.",
    ],
    [
      "Exit",
      12,
      "Step left, clear of the orange area. Pause with both items on.",
    ],
  ];
  if ((await page.locator("#guide").getAttribute("data-pair")) === "yes") {
    stages.push([
      "Two participants",
      25,
      "Both people in view. Keep a safe gap. Walk slowly side by side, pause, then turn back.",
    ]);
  }
  const observations = [];
  for (const [name, duration, instruction] of stages) {
    const states = {},
      tracks = {},
      frames = new Set();
    let simultaneous = 0,
      unclear = 0;
    const start = Date.now();
    console.log("Stage", name);
    while (Date.now() - start < duration * 1000) {
      const c = await request("/cameras/local");
      if (!c.session) throw Error("Stopped by operator");
      const ai = c.ai;
      let info =
        ai?.warning ||
        c.message ||
        "No track. Face the camera and adjust lighting.";
      if (ai?.workers?.length) {
        info = ai.workers.length + " in view";
        const key = c.session + "-" + ai.frame;
        if (!frames.has(key)) {
          frames.add(key);
          if (ai.workers.length >= 2) simultaneous++;
          for (const w of ai.workers) {
            const track = c.session + "-" + w.track;
            tracks[track] = (tracks[track] ?? 0) + 1;
            if (w.uncertain_zones.length) unclear++;
            const k = [
              w.helmet.state,
              w.vest.state,
              w.breaches.length
                ? "inside"
                : w.uncertain_zones.length
                  ? "uncertain"
                  : "outside",
            ].join("/");
            states[k] = (states[k] ?? 0) + 1;
          }
        }
      }
      await banner(
        Math.ceil(duration - (Date.now() - start) / 1000) +
          "s · " +
          instruction +
          "  |  " +
          info,
      );
      await sleep(380);
    }
    console.log("Observed helmet / vest / entry", name, JSON.stringify(states));
    observations.push({
      prompt: name,
      started: new Date(start).toISOString(),
      uniqueFramesWithPeople: frames.size,
      states,
      tracks,
      framesWithMultipleTracks: simultaneous,
      uncertainZoneReadings: unclear,
    });
    await writeFile(
      path.join(home, "observations.json"),
      JSON.stringify(observations, null, 2),
    );
  }
  await request("/cameras/local/stop", {});
  const cases = await request("/incidents");
  await writeFile(
    path.join(home, "incidents.json"),
    JSON.stringify(
      cases.map(
        ({
          id,
          category,
          track,
          session,
          confirmed,
          last_observed,
          resolved,
          state,
          evidence,
        }) => ({
          id,
          category,
          track,
          session,
          confirmed,
          last_observed,
          resolved,
          state,
          evidence,
        }),
      ),
      null,
      2,
    ),
  );
  console.log(
    "Observations are model readings only. Compare them with what actually happened.",
  );
  console.log(
    "Cases",
    cases.map((c) => [c.category, c.state, c.evidence]),
  );
  await banner(
    "Camera stopped. " +
      cases.length +
      " incidents. Review locally if needed. Window closes in 30 seconds.",
  );
  await sleep(30000);
}
try {
  await runGuide();
} catch (error) {
  if (
    error.message.includes("closed") ||
    error.message.includes("Stopped by operator")
  ) {
    console.log("Guided session ended by operator.");
  } else throw error;
} finally {
  if (csrf && context) await request("/cameras/local/stop", {}).catch(() => {});
  await browser?.close().catch(() => {});
  server.kill();
}
