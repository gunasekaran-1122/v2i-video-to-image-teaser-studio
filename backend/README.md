# Video to Product Launch Teaser Generator Backend

This repository contains the FastAPI backend described in the project specification.

## Phase 1: Backend Foundation

Phase 1 provides the application entry point, environment configuration, SQLAlchemy 2.x
async database setup, Alembic migration support, private storage location, health endpoint,
centralized exception handling, and the initial pytest setup.

## Setup

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
pytest -q
python -m uvicorn app.main:app --reload
```

The API documentation is available at `http://127.0.0.1:8000/docs`.

## PostgreSQL

Set `DATABASE_URL` in `.env` before using migrations or database-backed features:

```text
postgresql+asyncpg://v2i:v2i_password@localhost:5432/v2i
```

## Phase 2: Authentication

Phase 2 adds role and user persistence, Argon2 password hashing, HS256 JWT access
tokens, refresh-token persistence and rotation, logout, protected profile APIs,
and an Alembic migration for the authentication tables.

Authentication endpoints:

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/verify-otp`
- `POST /api/v1/auth/verify-otp/resend`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `POST /api/v1/auth/forgot-password`
- `POST /api/v1/auth/reset-password-by-otp`
- `GET /api/v1/users/me`
- `PUT /api/v1/users/me`

## Processing commands

Start Redis locally, then run the Celery worker:

```powershell
celery -A app.tasks.celery_app.celery_app worker --loglevel=INFO --pool=solo  
python -m uvicorn app.main:app --reload
```

Run migrations:

```powershell
python -m alembic -c alembic.ini upgrade head
```

## Minimal launch teaser template

The existing generations API produces a fixed 1080x1350 launch teaser; there is
no separate poster-generation endpoint. Video processing automatically extracts
and ranks frames, selects the best frame, and uses the pinned
`ZhengPeng7/BiRefNet` model to save a transparent product image. Wait for video
status `completed` before creating a teaser. A finished teaser reuses this
isolated product and does not call a hosted image-generation service.

Create a teaser with an authenticated request:

```http
POST /api/v1/videos/{video_id}/generations
Content-Type: application/json
```

```json
{
  "primary_color": "#153A62",
  "secondary_color": "#A9D6E5",
  "launch_date": "2027-01-15",
  "contact_email": "launch@example.com",
  "mobile_number": "+91 98765 43210"
}
```

The primary color remains the canvas color. The secondary color is lightened
slightly for the product glow and the launch-date badge. The fixed headline is
styled as a heading and subheading; the date appears in a rounded badge on the
right, with contact details along the bottom. The template adds no price, CTA,
logo, or AI-written text, and keeps the product image proportions.

Use `GET /api/v1/generations/{generation_id}` to poll status and
`GET /api/v1/generations/{generation_id}/images` to retrieve its image metadata.
Download the image with `GET /api/v1/images/{image_id}/download`. Apply the latest
Alembic migration and restart the API and Celery worker after deployment. The
React frontend lives in `../frontend`; it sends colors as `#RRGGBB` values, or you
can call the API directly from Swagger.

BiRefNet uses a 1024x1024 input. CUDA is selected automatically when available;
FP16 inference is used on CUDA and FP32 on CPU. The model requires a
Transformers-compatible PyTorch installation and several upstream dependencies,
which are listed in `requirements.txt`. A GPU with at least 4 GB of VRAM is
recommended; CPU inference works but is substantially slower and requires
additional system memory. Celery worker processes each load and reuse one model
instance, so keep GPU worker concurrency low (typically one worker process per
GPU). For CUDA, install the matching CUDA-enabled PyTorch/torchvision wheels
using the official PyTorch install selector; the default Windows wheels may be
CPU-only. The frame-visibility heuristic remains only for ranking extracted
frames; it is not used to produce the final product mask.

## Phase 3: Project Management

Phase 3 adds owner-scoped project CRUD. Project IDs are resolved only within the
authenticated user's projects. Request bodies never accept an owner or user ID.


