// Records the REAL live cockpit (localhost:3100) as five video segments.
// Main page + playbook only — the Practice tab is rehearsal and never filmed.
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";

const BASE = "http://localhost:3100";
const RAW = "out/cockpit-raw";
fs.mkdirSync(RAW, { recursive: true });
fs.mkdirSync("assets/footage", { recursive: true });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function shot(name, fn) {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({
    viewport: { width: 1600, height: 900 },
    recordVideo: { dir: RAW, size: { width: 1600, height: 900 } },
    deviceScaleFactor: 1,
  });
  const page = await ctx.newPage();
  await page.addInitScript(() => {
    document.addEventListener("DOMContentLoaded", () => {
      document.body.style.zoom = "1.25";
    });
  });
  await fn(page);
  const video = page.video();
  await ctx.close();
  const p = await video.path();
  const dest = path.join(RAW, `${name}.webm`);
  fs.renameSync(p, dest);
  await browser.close();
  console.log(`shot ${name} -> ${dest}`);
}

async function ready(page, url) {
  await page.goto(url, { waitUntil: "domcontentloaded" });
  await page.waitForSelector("h1", { timeout: 30000 });
  await page.addStyleTag({ content: "nextjs-portal{display:none!important}" });
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate(() => {
    document.body.style.zoom = "1.25";
    // dismiss any first-run help overlay if present
    const btn = [...document.querySelectorAll("button")].find((b) =>
      /got it|dismiss|close|continue/i.test(b.textContent || "")
    );
    if (btn) btn.click();
  });
  await sleep(1500);
}

async function scrollTo(page, sel, pause = 2600) {
  await page.evaluate((s) => {
    document.querySelector(s)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, sel);
  await sleep(pause);
}

// 1. tour: full main-page scroll past every competition panel
await shot("tour", async (page) => {
  await ready(page, BASE + "/");
  await sleep(2500);
  for (const id of ["#account", "#equity", "#guardrails", "#desk", "#spend", "#policy"]) {
    await scrollTo(page, id, 3000);
  }
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
  await sleep(2500);
});

// 2. guardrails: dwell on the risk cage, hover the meters so tooltips appear
await shot("guardrails", async (page) => {
  await ready(page, BASE + "/");
  await scrollTo(page, "#guardrails", 2000);
  const box = await page.locator("#guardrails").boundingBox();
  if (box) {
    for (let i = 0; i < 4; i++) {
      await page.mouse.move(box.x + box.width * (0.15 + i * 0.22), box.y + box.height * 0.78, { steps: 25 });
      await sleep(1800);
    }
  }
  await sleep(1500);
});

// 3. equity: pointer sweep across the observed-poll curve so the real tooltip tracks
await shot("equity", async (page) => {
  await ready(page, BASE + "/");
  await scrollTo(page, "#equity", 2000);
  const svg = page.locator('#equity svg[role="img"]');
  const box = await svg.boundingBox();
  if (box) {
    await page.mouse.move(box.x + 70, box.y + box.height / 2, { steps: 15 });
    await sleep(800);
    for (let i = 1; i <= 10; i++) {
      await page.mouse.move(box.x + 70 + ((box.width - 160) * i) / 10, box.y + box.height / 2, { steps: 30 });
      await sleep(450);
    }
    await sleep(1500);
  }
});

// 4. spend: cloud credits / tokens / activity panel dwell
await shot("spend", async (page) => {
  await ready(page, BASE + "/");
  await scrollTo(page, "#spend", 2500);
  const box = await page.locator("#spend").boundingBox();
  if (box) {
    await page.mouse.move(box.x + box.width * 0.3, box.y + box.height * 0.4, { steps: 20 });
    await sleep(2500);
    await page.mouse.move(box.x + box.width * 0.7, box.y + box.height * 0.6, { steps: 20 });
    await sleep(2500);
  }
});

// 5. playbook: the full policy / setups page scroll tour
await shot("playbook", async (page) => {
  await ready(page, BASE + "/playbook");
  await sleep(2000);
  const height = await page.evaluate(() => document.body.scrollHeight);
  const step = 700;
  for (let y = 0; y < height; y += step) {
    await page.evaluate((v) => window.scrollTo({ top: v, behavior: "smooth" }), y);
    await sleep(1600);
  }
  await sleep(1500);
});

console.log("all shots recorded");