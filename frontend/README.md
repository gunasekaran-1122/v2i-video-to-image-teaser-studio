# V2I Teaser Studio (React + Vite frontend)

Frontend for the "Video to Product Launch Teaser Generator" backend.
Screens: sign in / create account, dashboard (counts, in-progress items, recent teasers and videos), projects, project (video upload), video (processing progress + teaser form), teasers, teaser result (authenticated download), jobs.

## Run (Windows PowerShell)

Prerequisites: Node.js 18 or newer, and the backend running (API on port 8000, plus Redis and the Celery worker, otherwise videos stay `uploaded`).

```powershell
cd C:\dev\v2i\frontend
npm install
npm run dev
```

Open http://localhost:5173

In development Vite forwards `/api` to `http://127.0.0.1:8000`, so **no CORS change is needed**. If your API is elsewhere:

```powershell
$env:VITE_API_TARGET = "http://127.0.0.1:9000"; npm run dev
```

## Production build

```powershell
npm run build        # output in dist/
```

Serve `dist/` from any static host. If it is on a different origin from the API, set `VITE_API_BASE=https://your-api/api/v1` before building and add the site origin to the backend `CORS_ORIGINS`.

## How it maps to the backend

| UI | Calls |
|---|---|
| Create account | `POST /auth/register`, then `POST /auth/verify-otp` (the account is created only after the code is verified) |
| Session | bearer access token; on 401 one automatic `POST /auth/refresh`, then retry; sign out calls `POST /auth/logout` |
| Projects | `GET/POST/DELETE /projects`, `GET /projects/{id}` |
| Upload | `POST /videos/upload` (multipart `project_id` + `file`) |
| Processing | polls `GET /videos/{id}` every 3 s until `completed` or `failed`; then `GET /videos/{id}/frames` and `/product` |
| Teaser form | `POST /videos/{id}/generations` with the five fields |
| Result | polls `GET /generations/{id}` every 2 s, `GET /generations/{id}/images`, then `GET /images/{id}/download` with the bearer token (shown through an object URL) |
| Jobs | `GET /jobs` (auto-refreshes) |

Validation matches the backend: colours `#RRGGBB`, date `YYYY-MM-DD`, Indian mobile (10 digits starting 6-9, `+91` optional), password at least 12 characters.

## Colours

The interface palette is fixed (from the design reference): `#E4E4E4`, `#403734`, `#FE8A01`, `#38322F`, `#111111` (see `src/styles.css` and `src/util.js`).
The teaser colours are chosen by the user in a swatch palette (11 presets plus any custom colour or typed hex).

## Notes and limitations

- Tokens are kept in `localStorage` for simplicity. That is readable by any script on the page; for production consider an httpOnly cookie flow on the backend.
- The live preview is an approximation. The real image is rendered by the backend.
- The API does not serve frame or product images, so those screens show scores and sizes only.
- File upload shows a "Uploading" state, not a percentage.

## Layout

```
src/api.js            API client (token, refresh, errors)
src/auth.jsx          sign in / register / sign out context
src/util.js           validators, colour helpers, polling hook, brand palette
src/components/       Layout, TeaserForm, PaletteField, ShapeArt, TeaserPreview, ui
src/pages/            Login, Projects, ProjectDetail, Videos, VideoDetail, Teasers, GenerationView, Jobs
```
