# 0018: Next.js + TypeScript + Tailwind for the web app

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0 (implemented in M7; structure in ADR 0033)

## Context
The UI needs interactive highlighting of claims, a click-to-inspect evidence panel, an evaluation dashboard with charts, and shareable pages for examples.

## Decision
Next.js (App Router) with TypeScript and Tailwind CSS, deployed separately from the API. It calls the API over HTTP; it has no ML logic of its own.

## Alternatives considered
| Option | Why rejected |
|---|---|
| React + Vite | Fine for a single-page app, but no server rendering or routing conventions for shareable example and dashboard pages. |
| Streamlit | Fastest prototype, but limited control over inline sentence highlighting and layout; looks like a notebook, not a product. |

## Consequences
A second language (TypeScript) in the repo, building on my MERN experience. API response types are mirrored in TypeScript; we keep them in sync from the API's OpenAPI schema.

## How I would explain this in an interview
The frontend is a thin Next.js client: it renders highlights and evidence from the API's response and does no checking itself. I picked it over Streamlit because inline claim highlighting and shareable pages need real UI control.
