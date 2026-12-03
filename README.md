# V2I Teaser Studio

V2I Teaser Studio is a web application that converts a product video into a product launch teaser image. Users can create an account, organise videos into projects, upload a product video, process the video to extract frames, isolate the product from a selected frame, and generate a branded launch teaser.

## Key Features

- User registration, login, logout, token refresh, and authenticated sessions
- Email verification using OTP and password-reset flow
- User profile and profile-photo management
- Project creation, listing, viewing, and deletion
- Product video upload and processing-status tracking
- Video frame extraction and product-image isolation
- Background processing with Celery and Redis
- Product launch teaser generation with configurable colours, launch date, heading, subheading, email, and mobile number
- Generated-image listing and authenticated download
- Job-status tracking and progress updates

## Technology Stack

### Frontend
- React 18
- React Router
- Vite
- JavaScript and CSS

### Backend
- Python
- FastAPI
- SQLAlchemy (async)
- Pydantic Settings
- Alembic database migrations
- PostgreSQL
- Redis
- Celery
- OpenCV, Pillow, NumPy
- PyTorch and Hugging Face Transformers
- BiRefNet (`ZhengPeng7/BiRefNet`) for product foreground isolation

## Project Structure

```text
v2i code/
├── backend/
│   ├── app/
│   │   ├── api/routes/       # API route handlers
│   │   ├── core/             # Configuration, security, dependencies
│   │   ├── db/               # Database setup
│   │   ├── models/           # SQLAlchemy models
│   │   ├── repositories/     # Database access layer
│   │   ├── schemas/          # Request and response schemas
│   │   ├── services/         # Video, image, auth and project logic
│   │   ├── tasks/            # Celery background tasks
│   │   ├── utils/            # File and video utilities
│   │   └── main.py           # FastAPI application
│   ├── migrations/           # Alembic migrations
│   ├── storage/              # Uploaded and generated files (runtime data)
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── components/
    │   ├── pages/
    │   ├── api.js
    │   ├── auth.jsx
    │   └── App.jsx
    ├── package.json
    └── .env.example
```

## Prerequisites

Install the following before running the application:

- Python 3.11 or newer (use a version supported by your installed PyTorch build)
- Node.js 18 or newer and npm
- PostgreSQL
- Redis
- Git (optional, for cloning the repository)

The first product-isolation run downloads the BiRefNet model from Hugging Face. Model loading and inference require additional memory; a CUDA-capable GPU can be used when available, otherwise processing runs on CPU.

## Configuration

### 1. Backend environment

Open a terminal in the project directory:

```powershell
cd "v2i code\backend"
```

Create your local environment file from the example:

```powershell
Copy-Item .env.example .env
```

Edit `backend/.env` and set the values for your environment. At minimum, configure:

- `SECRET_KEY` — use a long, random secret (at least 32 characters)
- `DATABASE_URL` — PostgreSQL async connection URL
- `REDIS_URL` — Redis connection URL
- `CELERY_BROKER_URL` — Celery broker URL
- `CELERY_RESULT_BACKEND` — Celery result-backend URL
- `CORS_ORIGINS` — frontend origins allowed to call the API
- `FRONTEND_URL` — frontend base URL used in email links
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` — SMTP settings for verification and password-reset emails

Example local database URL:

```env
DATABASE_URL=postgresql+asyncpg://v2i:your_password@localhost:5432/v2i
```

Create the PostgreSQL database and user to match the URL you configure. Ensure PostgreSQL and Redis are running before starting the backend and worker.

**Security:** Never commit `.env`, real passwords, API keys, SMTP credentials, or production secrets. Keep `.env.example` limited to placeholder values. The project archive used to prepare this README contains a backend `.env` file; review it and rotate any credentials or secrets that may have been shared, and remove that file from version control.

### 2. Frontend environment

The frontend works locally without an environment file because Vite proxies `/api` requests to `http://127.0.0.1:8000`.

If your backend runs elsewhere, set `VITE_API_TARGET` before starting Vite:

```powershell
$env:VITE_API_TARGET = "http://127.0.0.1:8000"
```

For a production build where the frontend and API use different origins, configure `VITE_API_BASE` in the frontend environment and add the frontend origin to the backend `CORS_ORIGINS`.

## Installation and Local Development

Run each service in a separate terminal.

### 1. Start PostgreSQL and Redis

Make sure PostgreSQL and Redis are running and that the configured database exists.

### 2. Install and start the backend

```powershell
cd "v2i code\backend"

py -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
```

Apply database migrations:

```powershell
alembic upgrade head
```

Start the FastAPI development server:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend endpoints and interactive API documentation:

- Health check: `http://127.0.0.1:8000/health`
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

### 3. Start the Celery worker

Open another terminal:

```powershell
cd "v2i code\backend"
.\.venv\Scripts\Activate.ps1

celery -A app.tasks.celery_app.celery_app worker --loglevel=info --pool=solo
```

The `solo` pool is useful for local development on Windows. Keep Redis running; video processing and teaser generation are handled by background tasks.

### 4. Install and start the frontend

Open another terminal:

```powershell
cd "v2i code\frontend"

npm install
npm run dev
```

Open the frontend:

`http://localhost:5173`

## Typical Application Workflow

1. Register a user account and sign in.
2. Complete email verification if email verification is enabled in the configured environment.
3. Create a project.
4. Open the project and upload a product video.
5. Wait for the background video-processing job to finish.
6. The backend extracts frames and isolates the product from a selected frame.
7. Open the processed video and submit the teaser details, including the colour choices, launch date, heading/subheading, contact email, and mobile number.
8. Follow the generation progress.
9. Open the generated teaser and download the image.

## API Overview

The API is versioned under `/api/v1`. The main route groups are:

| Route group | Purpose |
|---|---|
| `/auth` | Registration, login, token refresh, logout, email verification and password reset |
| `/users` | User profile and profile-photo operations |
| `/projects` | Project management |
| `/videos` | Video upload, video details and processing |
| `/videos/{id}/frames` | Extracted video frames |
| `/videos/{id}/product` | Isolated product information |
| `/videos/{id}/generations` | Create teaser generations |
| `/generations` | Generation details and status |
| `/generations/{id}/images` | Generated image records |
| `/images` | Image download operations |
| `/jobs` | Background job status |

For exact request and response schemas, use the interactive Swagger documentation at `/docs` while the backend is running.

## Production Build

Build the frontend:

```powershell
cd "v2i code\frontend"
npm install
npm run build
```

The production frontend files are generated in `frontend/dist/`. Deploy that directory to a static web server or hosting provider.

For production deployment:

- Run FastAPI with a production ASGI server configuration; do not use `--reload`.
- Run PostgreSQL, Redis, and Celery worker processes as managed services.
- Configure HTTPS and production CORS origins.
- Use strong, unique secrets and production SMTP credentials.
- Configure persistent storage for uploaded videos, extracted frames, product images, avatars, and generated teasers.
- Do not expose the backend storage directory publicly; downloads should go through the authenticated API.
- Set appropriate upload limits, backups, monitoring, and resource limits for model inference.
- Build the frontend with the correct `VITE_API_BASE` value when it is hosted separately from the API.

## Tests

Backend tests are located in `backend/tests/`. With the backend virtual environment activated, run:

```powershell
cd "v2i code\backend"
pytest
```

Use a test environment and test database settings when running automated tests. Do not run tests against production data.

## Notes

- The generated teaser canvas is currently defined in the backend image-composition service as 1080 × 1350 pixels.
- The frontend polls processing and generation status to display progress.
- The frontend uses browser `localStorage` for authentication tokens in the current implementation. Review the security implications before production use.
- Product isolation downloads and loads the configured BiRefNet model when required.
- Actual processing speed depends on video length, machine resources, and whether CUDA is available.

## License

Add the project's chosen license here before publishing or distributing the repository.
