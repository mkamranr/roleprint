// Cross-browser and mobile smoke test: signs in through the UI and opens every main page in Chromium, Firefox and
// WebKit (Safari's engine), on desktop and phone viewports. Fails on a missing page heading, horizontal page
// overflow, or any browser console error / uncaught exception.
// Usage: BASE_URL=http://localhost:5173 E2E_EMAIL=... E2E_PASSWORD=... node smoke.mjs
import { chromium, devices, firefox, webkit } from "playwright";

const B = process.env.BASE_URL ?? "http://localhost:5173";
const EMAIL = process.env.E2E_EMAIL ?? "demo@example.com";
const PASSWORD = process.env.E2E_PASSWORD ?? "Roleprint-demo-2026";
const PAGES = ["/app", "/app/profile", "/app/resumes", "EDITOR", "/app/job-match", "/app/applications",
  "/app/cover-letters", "/app/templates", "/app/import", "/app/settings", "/help"];

const TARGETS = [
  ["chromium desktop", chromium, { viewport: { width: 1366, height: 800 } }],
  ["chromium Pixel 7", chromium, devices["Pixel 7"]],
  ["firefox desktop", firefox, { viewport: { width: 1280, height: 800 } }],
  ["webkit desktop", webkit, { viewport: { width: 1280, height: 800 } }],
  ["webkit iPhone 14", webkit, devices["iPhone 14"]],
  ["webkit iPad Mini", webkit, devices["iPad Mini"]],
];

let failures = 0;
for (const [name, type, options] of TARGETS) {
  let browser;
  try {
    browser = await type.launch(type === chromium && process.env.BROWSER_CHANNEL ? { channel: process.env.BROWSER_CHANNEL } : {});
  } catch (e) {
    console.log(`SKIP ${name}: ${e.message.split("\n")[0]} (run "npm run install-browsers")`);
    continue;
  }
  const ctx = await browser.newContext(options);
  const page = await ctx.newPage();
  const problems = [];
  // The signed-out session probe on /login legitimately returns 401.
  page.on("console", (m) => {
    if (m.type() === "error" && !(m.text().includes("401") && page.url().includes("/login"))) problems.push(`console: ${m.text()} @ ${page.url()}`);
  });
  page.on("pageerror", (e) => problems.push(`exception: ${e.message} @ ${page.url()}`));

  await page.goto(B + "/login");
  await page.getByLabel("Email").fill(EMAIL);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: /sign in/i }).click();
  await page.waitForURL(/\/app/, { timeout: 15000 });
  const resumes = await (await ctx.request.get(B + "/api/v1/resumes")).json();

  for (const p of PAGES) {
    if (p === "EDITOR" && !resumes.length) continue;
    const url = p === "EDITOR" ? `/app/resumes/${resumes[0].id}` : p;
    await page.goto(B + url);
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(300);
    if (!(await page.locator("h1").count())) problems.push(`${url}: no page heading`);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (overflow > 2) problems.push(`${url}: page scrolls sideways by ${overflow}px`);
  }
  console.log(`${problems.length ? "FAIL" : "ok  "} ${name}${problems.length ? "\n  " + problems.join("\n  ") : ""}`);
  failures += problems.length;
  await browser.close();
}
process.exit(failures ? 1 : 0);
