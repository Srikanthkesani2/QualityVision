# QualityVision — frontend

Premium industrial AI inspection UI for the existing local Flask + PatchCore backend.

## Setup
```bash
npm install          # or bun install
cp .env.example .env # set VITE_API_BASE_URL if the backend is not on 127.0.0.1:8000
npm run dev          # http://localhost:8080
npm run build
```
The Flask backend must allow CORS from the dev origin (e.g. `flask-cors`).

## Structure
- `src/lib/api.ts` — typed API client (all endpoints, error handling, image URL resolution)
- `src/lib/rules.ts` — enum values (delivery stages, decisions) and business rules; adjust values here if your backend uses different strings
- `src/lib/queries.ts` — TanStack Query hooks
- `src/components/qv/` — shell, kit, 3D bottle, image comparison, inspection result
- `src/routes/` — one file per page (TanStack Router file routes)

Stack note: routing uses TanStack Router (the project's framework) rather than React Router.
