// Accessibility audit: runs axe-core (WCAG 2.0/2.1/2.2 A and AA rules) on every main page and fails on any violation.
// Usage: BASE_URL=http://localhost:5173 E2E_EMAIL=... E2E_PASSWORD=... [ADMIN_EMAIL=... ADMIN_PASSWORD=...] node a11y.mjs
import { AxeBuilder } from "@axe-core/playwright";
import { chromium } from "playwright";

const B = process.env.BASE_URL ?? "http://localhost:5173";
const USER = { email: process.env.E2E_EMAIL ?? "demo@example.com", password: process.env.E2E_PASSWORD ?? "Roleprint-demo-2026" };
const ADMIN = process.env.ADMIN_EMAIL ? { email: process.env.ADMIN_EMAIL, password: process.env.ADMIN_PASSWORD } : null;
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

const browser = await chromium.launch(process.env.BROWSER_CHANNEL ? { channel: process.env.BROWSER_CHANNEL } : {});
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await ctx.newPage();
const found = [];

async function audit(name, url, prep) {
  await page.goto(B + url);
  await page.waitForLoadState("networkidle");
  if (prep) await prep();
  await page.waitForTimeout(500);
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  console.log(`${violations.length ? "FAIL" : "ok  "} ${name} (${url})`);
  for (const v of violations) {
    for (const n of v.nodes.slice(0, 5)) found.push(`${name}: [${v.impact}] ${v.id} — ${v.help}\n    ${n.target.join(" ")}  ${n.failureSummary?.split("\n")[1]?.trim() ?? ""}`);
  }
}

async function signIn(who) {
  await ctx.clearCookies();
  const r = await ctx.request.post(B + "/api/v1/auth/login", { data: who });
  if (!r.ok()) throw new Error(`Sign-in failed for ${who.email}: ${r.status()}`);
}

for (const [name, url] of [["landing", "/"], ["login", "/login"], ["register", "/register"],
  ["privacy", "/privacy"], ["terms", "/terms"], ["help", "/help"]]) await audit(name, url);

await signIn(USER);
const first = async (path) => (await (await ctx.request.get(B + path)).json())[0];
const resume = await first("/api/v1/resumes");
const application = await first("/api/v1/applications");
const letter = await first("/api/v1/cover-letters");

await audit("dashboard", "/app");
await audit("profile", "/app/profile");
await audit("resumes", "/app/resumes");
if (resume) {
  await audit("resume editor", `/app/resumes/${resume.id}`);
  for (const tab of ["Design", "Country", "Quality"]) {
    await audit(`resume editor: ${tab}`, `/app/resumes/${resume.id}`, async () => {
      const t = page.getByRole("tab", { name: tab });
      if (await t.count()) await t.first().click();
    });
  }
}
await audit("job match", "/app/job-match");
await audit("applications", "/app/applications");
if (application) await audit("application pack", `/app/applications/${application.id}`);
await audit("cover letters", "/app/cover-letters");
if (letter) await audit("cover letter editor", `/app/cover-letters/${letter.id}`);
await audit("templates", "/app/templates");
await audit("import", "/app/import");
await audit("settings", "/app/settings");

if (ADMIN) {
  await signIn(ADMIN);
  await audit("admin console", "/app/admin");
}

await browser.close();
if (found.length) {
  console.log(`\n${found.length} violation(s):\n` + found.join("\n"));
  process.exit(1);
}
console.log("\nNo axe violations.");
