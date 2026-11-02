import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdir, mkdtemp, access, writeFile } from "node:fs/promises";
import net from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const qa = path.join(root, ".qa-tools");
await mkdir(qa, { recursive: true });
process.env.PLAYWRIGHT_BROWSERS_PATH ||= path.join(qa, "browsers");
const { chromium } = await import("playwright");
await access(path.join(root, "frontend/dist/index.html"));

const probe = net.createServer();
probe.listen(0, "127.0.0.1");
await once(probe, "listening");
const port = probe.address().port;
await new Promise(resolve => probe.close(resolve));
const base = "http://127.0.0.1:" + port;
const temp = await mkdtemp(path.join(qa, "responsive-"));
const backend = spawn("python3", [path.join(root, "backend/server.py")], {
  cwd: root,
  env: { ...process.env, HOST: "127.0.0.1", PORT: String(port), APP_ORIGIN: base,
    PAYMENT_MODE: "simulation", DATABASE_PATH: path.join(temp, "test.sqlite3") },
  stdio: ["ignore", "pipe", "pipe"],
});
let backendErrors = "";
backend.stderr.on("data", chunk => { backendErrors += chunk; });
let browser;
const failures = [];
try {
  let ready = false;
  for (let i = 0; i < 100; i++) {
    try { if ((await fetch(base + "/api/health")).ok) { ready = true; break; } } catch {}
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  assert(ready, "Isolated API did not start: " + backendErrors);
  const browserEnv = { ...process.env };
  const localLibraries = path.join(qa, "runtime/usr/lib/x86_64-linux-gnu");
  try {
    await access(localLibraries);
    browserEnv.LD_LIBRARY_PATH = localLibraries + (browserEnv.LD_LIBRARY_PATH ? ":" + browserEnv.LD_LIBRARY_PATH : "");
  } catch { /* Normal installations use their system browser libraries. */ }
  browser = await chromium.launch({ headless: true, env: browserEnv });
  const context = await browser.newContext();
  const user = "responsive_creator_check";
  const password = "Responsive123!";
  let response = await context.request.post(base + "/api/auth/signup", { data: {
    username: user, displayName: "Wanjiku Njeri and the Nairobi Creative Community",
    email: "responsive@example.com", phone: "0712345678", password, termsAccepted: true,
  } });
  assert.equal(response.status(), 201, await response.text());
  response = await context.request.put(base + "/api/me", { data: {
    bio: "Kenyan creativity and community. " + "SupportTheJourney".repeat(12),
    location: "Nairobi", website: "https://example.com/" + "creative".repeat(16),
  } });
  assert.equal(response.status(), 200);
  for (const [index, amount] of [15000, 250].entries()) {
    const token = crypto.randomUUID() + crypto.randomUUID();
    response = await context.request.post(base + "/api/creators/" + user + "/tips", {
      headers: { "X-Checkout-Token": token }, data: {
        amount, phone: "0711111111", requestKey: crypto.randomUUID(),
        supporterName: "A supporter with a long display name from our creative circle",
        message: "Thank you for creating! " + "CommunitySupport".repeat(12),
      },
    });
    assert.equal(response.status(), 201, await response.text());
    if (!index) {
      const checkout = await response.json();
      response = await context.request.post(base + "/api/tips/" + checkout.tip.id + "/simulate", {
        headers: { "X-Checkout-Token": token }, data: { outcome: "paid" },
      });
      assert.equal(response.status(), 200);
    }
  }
  response = await context.request.post(base + "/api/withdrawals", {
    data: { amount: 500, password, requestKey: crypto.randomUUID() },
  });
  assert.equal(response.status(), 201);

  const page = await context.newPage();
  page.on("pageerror", error => failures.push({ type: "runtime", message: error.message, url: page.url() }));
  const routes = ["/", "/home", "/explore", "/u/" + user, "/login", "/signup", "/forgot-password",
    "/reset-password#test-token", "/dashboard", "/dashboard/transactions", "/dashboard/profile", "/dashboard/settings"];
  const widths = [320, 360, 390, 480, 768, 820, 1024, 1280, 1440, 1920];
  let checked = 0;
  for (const width of widths) {
    console.log("Checking width " + width + "px");
    await page.setViewportSize({ width, height: width < 650 ? 844 : 900 });
    for (const route of routes) {
      await page.goto(base + route, { waitUntil: "load" });
      await page.locator("h1,h2").first().waitFor({ state: "visible" });
      await page.waitForFunction(() => ![...document.querySelectorAll("[role=status]")].some(el => el.textContent.includes("Loading")));
      const report = await page.evaluate(() => {
        const viewport = document.documentElement.clientWidth;
        const width = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth);
        const offending = [...document.querySelectorAll("body *")].filter(el => {
          const r = el.getBoundingClientRect();
          return r.width && r.height && (r.right > viewport + 2 || r.left < -2) &&
            getComputedStyle(el).position !== "fixed";
        }).slice(0, 8).map(el => ({ tag: el.tagName, class: el.className,
          right: Math.round(el.getBoundingClientRect().right), width: Math.round(el.getBoundingClientRect().width) }));
        return { viewport, width, offending };
      });
      if (report.width > width + 2) failures.push({ type: "overflow", route, width, ...report });
      const heading = page.locator("h1,h2").first();
      assert(await heading.isVisible(), "Missing visible page heading for " + route);
      checked++;
      if (process.env.RESPONSIVE_SCREENSHOTS === "1" &&
          ((width === 390 && ["/login", "/signup", "/dashboard", "/dashboard/transactions", "/u/" + user].includes(route)) ||
           (width === 1440 && route === "/home"))) {
        await page.screenshot({ path: path.join(qa, width + "-" + route.replaceAll("/", "_").replaceAll("#", "_") + ".png"), fullPage: true });
      }
    }
  }
  for (const width of [320, 768, 1024]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(base + "/home", { waitUntil: "networkidle" });
    const toggle = page.locator(".nav-menu-toggle");
    if (width < 1024) {
      await toggle.click();
      assert.equal(await toggle.getAttribute("aria-expanded"), "true");
      assert(await page.locator(".nav-menu").getByRole("link", { name: "Creators", exact: true }).isVisible());
      await page.keyboard.press("Escape");
      assert.equal(await toggle.getAttribute("aria-expanded"), "false");
      assert(await toggle.evaluate(el => el === document.activeElement));
      await toggle.click();
      await page.locator(".nav-menu").getByRole("link", { name: "Creators", exact: true }).click();
      await page.waitForURL("**/explore");
      assert.equal(await toggle.getAttribute("aria-expanded"), "false");
    } else {
      assert(await page.locator(".nav-menu").getByRole("link", { name: "Creators", exact: true }).isVisible());
    }
  }
  // Confirm the mobile menu still exposes sign-in for guests.
  const guest = await browser.newContext({ viewport: { width: 320, height: 844 } });
  const guestPage = await guest.newPage();
  await guestPage.goto(base + "/home", { waitUntil: "networkidle" });
  await guestPage.getByRole("button", { name: "Open navigation" }).click();
  assert(await guestPage.locator(".nav-menu").getByRole("link", { name: "Sign in" }).isVisible());
  await guest.close();
  const report = { checked, widths, failures };
  await writeFile(path.join(qa, "responsive-report.json"), JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
  assert.equal(failures.length, 0, "Responsive layout checks failed; see .qa-tools/responsive-report.json");
} finally {
  if (browser) await browser.close();
  backend.kill("SIGTERM");
  await once(backend, "exit").catch(() => {});
}
