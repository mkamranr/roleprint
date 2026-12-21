# Browser checks

These scripts run against a running Roleprint instance: either local dev (`npm run dev` plus uvicorn) or a staging stack. Point them at an account that has some data, for example the `seed-demo` account.

```bash
cd e2e
npm install
npm run install-browsers          # Chromium, Firefox and WebKit builds for Playwright

# Accessibility: axe-core WCAG 2.0/2.1/2.2 A + AA rules on every page. Exits 1 on any violation.
BASE_URL=http://localhost:5173 E2E_EMAIL=demo@example.com E2E_PASSWORD='Roleprint-demo-2026' \
ADMIN_EMAIL=admin@example.com ADMIN_PASSWORD='…' npm run a11y

# Cross-browser and mobile smoke test: Chromium, Firefox and WebKit on desktop, phone and tablet viewports.
BASE_URL=http://localhost:5173 E2E_EMAIL=demo@example.com E2E_PASSWORD='Roleprint-demo-2026' npm run smoke
```

Set `BROWSER_CHANNEL=chrome` or `BROWSER_CHANNEL=msedge` to run the Chromium checks in an installed Chrome or Edge.

Automated checks catch only some accessibility problems. Before a release, also do a short manual pass:
- keyboard only: tab order, visible focus, modals trap and restore focus, Escape closes;
- a screen reader (NVDA or VoiceOver): page titles and headings, form labels and errors, status messages;
- 200% zoom and a 320 px wide window.

Last results: 2026-12-21.
- `a11y`: no violations on any page, including the editor tabs and the Admin Console.
- `smoke`: all pages passed in Chromium desktop, Chromium on Pixel 7, Firefox, WebKit desktop, WebKit on iPhone 14 and WebKit on iPad Mini.
