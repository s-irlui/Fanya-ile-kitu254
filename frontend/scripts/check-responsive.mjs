import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdir, mkdtemp, access, writeFile, readdir, readFile } from "node:fs/promises";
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
let python = "python3";
try { await access(path.join(root, ".venv/bin/python")); python = path.join(root, ".venv/bin/python"); } catch {}
const backendArgs = process.env.CHECK_GUNICORN === "1"
  ? ["-m", "gunicorn", "--chdir", path.join(root, "backend"), "--bind", "127.0.0.1:" + port, "--workers", "1", "--threads", "4", "wsgi:create_app()"]
  : [path.join(root, "backend/server.py")];
const backend = spawn(python, backendArgs, {
  cwd: root,
  env: { ...process.env, PYTHON_DOTENV_DISABLED: "1", HOST: "127.0.0.1", PORT: String(port), APP_ORIGIN: base,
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
  await context.addInitScript(() => {
    Object.defineProperty(crypto,"randomUUID",{value:undefined,configurable:true});
  });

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
    "/reset-password#test-token", "/dashboard", "/dashboard/transactions", "/dashboard/profile", "/dashboard/settings", "/dashboard/tools", "/faq", "/terms", "/privacy", "/verify-email#test-token", "/missing-page", "/admin"];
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
          ((width === 390 && ["/login", "/signup", "/dashboard", "/dashboard/transactions", "/dashboard/tools", "/faq", "/u/" + user].includes(route)) ||
           (width === 1440 && route === "/home"))) {
        await page.screenshot({ path: path.join(qa, width + "-" + route.replaceAll("/", "_").replaceAll("#", "_") + ".png"), fullPage: true });
      }
    }
  }

  // A contribution from another request must appear without navigating or refreshing.
  await page.goto(base + "/dashboard", { waitUntil: "networkidle" });
  const liveToken = crypto.randomUUID() + crypto.randomUUID();
  response = await context.request.post(base + "/api/creators/" + user + "/tips", {
    headers: { "X-Checkout-Token": liveToken }, data: {
      amount: 1234, phone: "0711111111", requestKey: crypto.randomUUID(),
      supporterName: "Live update supporter", message: "Confirmed in another window",
    },
  });
  assert.equal(response.status(), 201);
  const liveCheckout = await response.json();
  response = await context.request.post(base + "/api/tips/" + liveCheckout.tip.id + "/simulate", {
    headers: { "X-Checkout-Token": liveToken }, data: { outcome: "paid" },
  });
  assert.equal(response.status(), 200);
  await page.waitForFunction(() => document.querySelector(".dashboard-stat-card > strong")?.textContent.includes("16,234"),
    null, { timeout: 15000 });
  await page.getByText("Live update supporter", { exact: true }).waitFor();
  const accountForPayout = await (await context.request.get(base + "/api/me")).json();
  const requestedPayout = accountForPayout.withdrawals.find(item => item.status === "requested");
  assert(requestedPayout);
  response = await context.request.post(base + "/api/withdrawals/" + requestedPayout.id + "/simulate",
    { data: { outcome: "paid" } });
  assert.equal(response.status(), 200);
  await page.locator(".payout-receipt").first().waitFor({ timeout: 15000 });
  assert((await page.locator(".payout-receipt").first().textContent()).includes("SIM-"));
  // A transient outage keeps the last confirmed figures and recovers on reconnect.
  await page.route("**/api/me", route => route.fulfill({ status: 503, contentType: "application/json",
    body: JSON.stringify({ error: "Temporary test outage" }) }));
  await page.getByText(/Updates are temporarily interrupted/).waitFor({ timeout: 15000 });
  assert((await page.locator(".dashboard-stat-card > strong").first().textContent()).includes("16,234"));
  await page.unroute("**/api/me");
  await page.evaluate(() => window.dispatchEvent(new Event("online")));
  await page.getByText(/Updates are temporarily interrupted/).waitFor({ state: "hidden", timeout: 15000 });

  await page.goto(base + "/dashboard/transactions", { waitUntil: "networkidle" });
  const transactionToken = crypto.randomUUID() + crypto.randomUUID();
  response = await context.request.post(base + "/api/creators/" + user + "/tips", {
    headers: { "X-Checkout-Token": transactionToken }, data: {
      amount: 450, phone: "0711111111", requestKey: crypto.randomUUID(), supporterName: "Pending live contribution",
    },
  });
  const pendingCheckout = await response.json();
  assert.equal(response.status(), 201);
  const liveRow = page.locator(".transaction-row").filter({ hasText: pendingCheckout.tip.id });
  await liveRow.waitFor({ timeout: 15000 });
  assert(await liveRow.getByText("Pending", { exact: true }).isVisible());
  response = await context.request.post(base + "/api/tips/" + pendingCheckout.tip.id + "/simulate", {
    headers: { "X-Checkout-Token": transactionToken }, data: { outcome: "paid" },
  });
  assert.equal(response.status(), 200);
  await liveRow.getByText("Completed", { exact: true }).waitFor({ timeout: 15000 });
  console.log("Passed automatic dashboard/transaction updates and network recovery.");

  // Exercise the new workflows against the isolated simulation database.
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto(base + "/dashboard/tools", { waitUntil: "networkidle" });
  const phoneCard = page.locator(".verification-option").filter({ has: page.getByRole("heading", { name: "M-Pesa mobile number", exact: true }) });
  await phoneCard.locator('input[name="password"]').fill(password);
  await phoneCard.getByRole("button", { name: "Send verification code", exact: true }).click();
  await page.getByText("Verification queued. Check your inbox or phone.", { exact: true }).waitFor();
  const mailWorker = spawn(python, [path.join(root, "backend/worker.py"), "--once"], {
    cwd: root, env: { ...process.env, PYTHON_DOTENV_DISABLED: "1", PAYMENT_MODE: "simulation", APP_ORIGIN: base, DATABASE_PATH: path.join(temp, "test.sqlite3") },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let workerError = "";
  mailWorker.stderr.on("data", chunk => { workerError += chunk; });
  const [workerCode] = await once(mailWorker, "exit");
  assert.equal(workerCode, 0, workerError);
  const messages = await Promise.all((await readdir(path.join(temp, "outbox"))).map(async file => JSON.parse(await readFile(path.join(temp, "outbox", file), "utf8"))));
  const sms = messages.find(message => message.channel === "sms");
  assert(sms, "Simulation verification SMS was not written");
  const code = sms.body.match(/code: (\d{6})/)[1];
  await phoneCard.locator('input[name="token"]').fill(code);
  await phoneCard.getByRole("button", { name: "Confirm phone", exact: true }).click();
  await phoneCard.getByText("Verified", { exact: true }).waitFor();

  const supportForm = page.locator("#support form");
  await supportForm.locator('input[name="reference"]').fill("browser-check-reference");
  await supportForm.locator('textarea[name="message"]').fill("Please investigate my test payment reference.");
  await supportForm.getByRole("button", { name: "Send support request", exact: true }).click();
  await page.locator(".support-case").getByText("Please investigate my test payment reference.", { exact: true }).waitFor();

  await page.goto(base + "/dashboard/profile", { waitUntil: "networkidle" });
  const png = await page.evaluate(() => {
    const canvas = document.createElement("canvas"); canvas.width = canvas.height = 24;
    const context = canvas.getContext("2d"); context.fillStyle = "#147c53"; context.fillRect(0,0,24,24);
    return canvas.toDataURL("image/png").split(",")[1];
  });
  const uploadResponse = page.waitForResponse(response => response.url().endsWith("/api/me/avatar") && response.request().method() === "POST");
  await page.locator('input[type="file"]').setInputFiles({ name: "profile.png", mimeType: "image/png", buffer: Buffer.from(png, "base64") });
  assert.equal((await uploadResponse).status(), 201);
  await page.locator(".profile-photo-preview img").waitFor();
  const assetUrl = await page.locator(".profile-photo-preview img").getAttribute("src");
  assert.equal((await context.request.get(base + assetUrl)).status(), 200);

  await page.goto(base + "/dashboard", { waitUntil: "networkidle" });
  await page.getByRole("button", { name: "QR", exact: true }).click();
  await page.getByRole("link", { name: "Download event poster", exact: true }).waitFor();
  assert((await page.getByRole("link", { name: "Download event poster", exact: true }).getAttribute("href")).startsWith("data:image/png"));
  assert((await page.getByRole("link", { name: "WhatsApp", exact: true }).getAttribute("href")).includes(encodeURIComponent("/u/" + user)));
  await page.route("**/api/config", async route => {
    const upstream=await route.fetch();
    const data=await upstream.json();
    await route.fulfill({response:upstream,json:{...data,shareOrigin:"http://192.168.100.8:5173"}});
  });
  await page.goto(base+"/u/"+user,{waitUntil:"networkidle"});
  await page.getByRole("button",{name:"QR Code",exact:true}).click();
  await page.getByAltText("QR code linking to http://192.168.100.8:5173/u/"+user,{exact:true}).waitFor();
  assert((await page.getByRole("link",{name:"WhatsApp",exact:true}).getAttribute("href")).includes(
    encodeURIComponent("http://192.168.100.8:5173/u/"+user)));
  await page.locator('input[type="tel"]').fill("0711111111");
  const lanCheckout=page.waitForResponse(r=>r.url().endsWith("/api/creators/"+user+"/tips") && r.request().method()==="POST");
  await page.getByRole("button",{name:/Test KES .* payment/}).click();
  assert.equal((await lanCheckout).status(),201);
  await page.getByRole("button",{name:"Simulate cancellation",exact:true}).click();
  await page.getByText("Payment failed or cancelled",{exact:true}).waitFor();
  await page.unroute("**/api/config");
  console.log("Passed LAN QR destination and phone HTTP checkout without crypto.randomUUID.");

  const preview = await context.request.get(base + "/u/" + user);
  assert((await preview.text()).includes('property="og:image"'));

  await page.goto(base + "/faq", { waitUntil: "networkidle" });
  await page.getByRole("button", { name: "Change language" }).click();
  await page.getByRole("heading", { name: "Ufafanuzi kidogo husaidia sana." }).waitFor();
  assert.equal(await page.locator("html").getAttribute("lang"), "sw");
  await page.getByRole("button", { name: "Change language" }).click();
  console.log("Passed verification, support, photo upload, QR poster, preview metadata and language workflows.");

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
  await guestPage.goto(base + "/signup", { waitUntil: "networkidle" });
  await guestPage.locator('input[name="phone"]').fill("0712345678");
  await guestPage.locator('input[name="displayName"]').fill("Signup Browser Check");
  await guestPage.locator('input[name="username"]').fill("@browser_signup");
  await guestPage.locator('input[name="email"]').fill("signup-browser@example.com");
  await guestPage.locator('input[name="password"]').fill("BrowserSignup123!");
  await guestPage.locator('input[name="confirmPassword"]').fill("BrowserSignup123!");
  await guestPage.locator('input[name="termsAccepted"]').check();
  const createdAccount = guestPage.waitForResponse(response => response.url().endsWith("/api/auth/signup") && response.request().method() === "POST");
  await guestPage.getByRole("button", { name: "Create account", exact: true }).click();
  const accountResponse = await createdAccount;
  assert.equal(accountResponse.status(), 201, await accountResponse.text());
  await guestPage.waitForURL("**/dashboard");
  await guestPage.reload({ waitUntil: "networkidle" });
  assert(guestPage.url().endsWith("/dashboard"), "Signup session did not survive reload");
  console.log("Passed actual mobile signup form and persistent login session.");
  // A creator cannot open platform administration, even by calling the API.
  assert.equal((await guest.request.get(base + "/api/admin/overview")).status(), 403);
  const grantAdmin = spawn(python, [path.join(root, "backend/operations.py"), "set-role", "browser_signup", "--role", "admin"], {
    cwd: root, env: { ...process.env, PYTHON_DOTENV_DISABLED: "1", PAYMENT_MODE: "simulation",
      DATABASE_PATH: path.join(temp, "test.sqlite3") }, stdio: ["ignore", "pipe", "pipe"],
  });
  let grantError = "";
  grantAdmin.stderr.on("data", chunk => { grantError += chunk; });
  const [grantCode] = await once(grantAdmin, "exit");
  assert.equal(grantCode, 0, grantError);
  assert.equal((await guest.request.get(base + "/api/me")).status(), 401);
  await guestPage.goto(base + "/admin", { waitUntil: "networkidle" });
  await guestPage.waitForURL("**/login");
  await guestPage.locator('input[name="email"]').fill("signup-browser@example.com");
  await guestPage.locator('input[name="password"]').fill("BrowserSignup123!");
  await guestPage.getByRole("button", { name: "Sign in", exact: true }).click();
  await guestPage.waitForURL("**/admin");
  await guestPage.getByRole("heading", { name: "Platform overview", exact: true }).waitFor();
  await guestPage.getByText("Administrator · @browser_signup", { exact: true }).waitFor();
  assert.equal((await guest.request.get(base + "/api/admin/overview")).status(), 200);

  const supportCase = guestPage.locator("#admin-support .admin-record").filter({ hasText: "Please investigate my test payment reference." });
  await supportCase.locator('textarea[name="message"]').fill("Your test payment has been reviewed by the administrator.");
  await supportCase.locator('input[name="password"]').fill("BrowserSignup123!");
  await supportCase.locator('input[name="close"]').check();
  await supportCase.getByRole("button", { name: "Send reply", exact: true }).click();
  await guestPage.getByText("Reply saved and delivery queued.", { exact: true }).waitFor();
  const clientCases = await (await context.request.get(base + "/api/me/support")).json();
  assert(clientCases.cases.some(item => item.reply === "Your test payment has been reviewed by the administrator." && item.status === "closed"));

  for (const width of [320, 768, 1440]) {
    await guestPage.setViewportSize({ width, height: 900 });
    const scrollWidth = await guestPage.evaluate(() => Math.max(document.body.scrollWidth, document.documentElement.scrollWidth));
    if (scrollWidth > width + 2) failures.push({ type: "admin-overflow", width, scrollWidth });
    checked++;
  }
  console.log("Passed creator/admin separation, private role assignment, admin login and support reply.");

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
