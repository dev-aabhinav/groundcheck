# 0033: Web app: a thin client, typed from OpenAPI, with generated data files for the dashboard and gallery

- **Status:** accepted
- **Date:** 2026-12-16
- **Milestone:** M7

## Context
ADR 0018 chose Next.js + TypeScript + Tailwind. M7 needs four pages:
- a check page with claim highlighting and an evidence panel;
- an examples gallery that works in demo mode and when the API is down;
- an evaluation dashboard;
- share pages for saved checks.

Two risks drive the design:
- **Field drift:** the TypeScript side silently disagreeing with the Python report models.
- **Number drift:** the dashboard showing numbers that are not in a saved run.

## Decision
- **Thin client.** All checking stays in the API. The browser calls `POST /check` and `GET /checks/{id}` at `NEXT_PUBLIC_API_URL` and renders the `CheckReport` it gets back. No checking logic is duplicated in TypeScript.
- **Types generated from OpenAPI.** `python -m api.export_openapi` writes `web/openapi.json`; `npm run gen:types` (openapi-typescript) turns it into `src/lib/api-schema.ts`. Drift is caught twice:
  - a pytest test fails if `openapi.json` is stale;
  - the CI web job fails if the generated types are stale.

  The OpenAPI schema is a public contract, so generating from it avoids a second hand-written copy of every model.
- **Dashboard and gallery from generated JSON, shipped with the site.**
  - `eval/build_dashboard.py` copies test-split metrics, intervals, commits and commands from `eval/results/*/run.json` into `web/src/data/evaluation.json`.
  - `eval/build_gallery.py` runs the real default pipeline on fixed inputs and writes `web/src/data/examples.json`.
  - `tests/test_web_data.py` fails when either file disagrees with the runs, the API models or the inputs.
  - Both pages are rendered at build time, so they work with no API at all (demo mode, outages).
- **No chart or UI component library.** Two charts (dot-and-whisker intervals, a reliability diagram) are about 100 lines of HTML and SVG. One series and one colour, a visible table with the same numbers, and hover text on every mark.
- **Verdicts never by colour alone.** Each label has an icon, a word, a tint and an underline style (solid, wavy, dotted). Claims can be selected with the keyboard.
- **Testing:** Vitest + Testing Library for pure functions and components, with `fetch` stubbed for error states. A real gallery report is used as a fixture, so a component that cannot render real data fails. The pages were also checked by hand in a real browser at desktop and phone sizes, in light and dark mode.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Hand-written TypeScript interfaces | Two copies of every model; a renamed field shows up as a blank on the page instead of a build error |
| Serve the dashboard from an API endpoint reading `eval/results/` | The API image would need the results folder; the dashboard would go down with the API; numbers can change without a site rebuild being reviewed |
| Compute gallery reports in the browser on load | Needs the API, so demo mode and outages would break the gallery; slower first view |
| A charting library (Recharts, Chart.js) | Adds a dependency and a learning surface for two small charts; less control over accessibility details |
| Playwright end-to-end tests in CI | Valuable later (M9 added a lighter version: the deploy job fetches the live pages and checks their content); for now component tests plus a manual browser check keep CI fast |
| ESLint | Type checking with `strict` and `noUncheckedIndexedAccess` catches the bugs that matter here; can be added if the app grows |

## Consequences
- Changing an API model needs three regenerations: the OpenAPI file, the TypeScript types and the gallery. Tests say which one is missing.
- The dashboard changes only when someone reruns `build_dashboard.py` and commits, so every change to a published number is visible in the git history.
- Gallery reports are a snapshot of one commit (recorded in the file). After an improvement (M8) they are rebuilt, and the diff shows what changed.
- Saved reports from older versions are rendered as stored. If a later report shape drops a field, old share links may render partially.

## How I would explain this in an interview
The frontend is a thin renderer of the API's report, typed from the API's own OpenAPI schema so a renamed field breaks the build rather than the page. The dashboard and gallery are generated files built from saved runs and real pipeline output, and tests fail if they drift. That way the site can never show a number I cannot trace to a run.
