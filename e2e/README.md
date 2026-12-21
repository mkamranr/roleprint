# Browser checks

Automated accessibility and cross-browser checks that run against a running Roleprint instance (local dev or staging).

| Script | What it checks |
| --- | --- |
| `npm run a11y` | Runs [axe-core](https://github.com/dequelabs/axe-core) WCAG 2.0, 2.1 and 2.2 A/AA rules on every page. Exits with code 1 on any violation. |
| `npm run smoke` | Loads every page in Chromium, Firefox and WebKit on desktop, phone and tablet viewports. |

## Setup

```bash
cd e2e
npm install
npm run install-browsers
```

The app must be running, and you need an account with some data. The `seed-demo` account works well for this.

## Usage

```bash
export BASE_URL=http://localhost:5173
export E2E_EMAIL=demo@example.com
export E2E_PASSWORD='Roleprint-demo-2026'

npm run a11y
npm run smoke
```

## Options

| Variable | Default | Purpose |
| --- | --- | --- |
| `BASE_URL` | `http://localhost:5173` | App URL |
| `E2E_EMAIL`, `E2E_PASSWORD` | demo account | Account used for signed-in pages |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | not set | Also audit the Admin Console (`a11y` only) |
| `BROWSER_CHANNEL` | bundled Chromium | Set to `chrome` or `msedge` to use an installed browser |

## Manual checks before a release

Automated tools catch only some accessibility problems. Also check:

- **Keyboard only:** tab order and visible focus; modals trap focus, restore it when closed, and close with Escape.
- **Screen reader** (NVDA or VoiceOver): page titles, headings, form labels and errors, and status messages.
- **Zoom and narrow screens:** 200% zoom and a 320 px wide window.
