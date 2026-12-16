# Web app

The GroundCheck site: Next.js (App Router) + TypeScript + Tailwind CSS. It is a thin client of the API and does no checking itself. Design: [ADR 0018](../docs/adr/0018-nextjs-frontend.md) and [ADR 0033](../docs/adr/0033-web-app-structure.md).

## Run

```bash
npm ci
cp .env.example .env.local   # optional: NEXT_PUBLIC_API_URL, default http://localhost:8000
npm run dev                  # http://localhost:3000
```

The check page and share links need the API (`uv run uvicorn api.main:app` from the repo root). The API allows `http://localhost:3000` by default (`GROUNDCHECK_CORS_ORIGINS`). The examples and evaluation pages are built from committed data and work without it.

## Checks

```bash
npm run typecheck            # tsc, strict
npm test                     # Vitest + Testing Library
npm run build                # production build
```

## Generated files: do not edit by hand

| File | Made by | Guarded by |
|---|---|---|
| `openapi.json` | `uv run python -m api.export_openapi` | `tests/test_web_data.py` |
| `src/lib/api-schema.ts` | `npm run gen:types` (from `openapi.json`) | CI web job (`git diff --exit-code`) |
| `src/data/evaluation.json` | `uv run python eval/build_dashboard.py` (from `eval/results/`, `bench/results/`) | `tests/test_web_data.py` |
| `src/data/examples.json` | `uv run python eval/build_gallery.py` (real pipeline, inputs in `eval/gallery/`) | `tests/test_web_data.py` |

## Layout

| Path | What it holds |
|---|---|
| `src/app/` | Pages: `/` (check), `/examples`, `/examples/[id]`, `/evaluation`, `/checks/[id]` |
| `src/components/` | Report view, highlighted answer, evidence panel, source card, fixes, form, charts |
| `src/lib/` | API client and types, answer segmentation, formatting, data loaders |
