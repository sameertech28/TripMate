# TripMate

A verified travel companion and trip planning platform for Nepal.

## Architecture

TripMate follows a feature-based modular monolith layout inside Django:

```text
tripmate/
├── .github/workflows/ci.yml
├── src/
│   ├── manage.py
│   ├── core/
│   │   ├── config/        # env.py, settings.py, asgi.py, wsgi.py, urls.py
│   │   ├── security/      # auth_middleware.py, permissions.py, hashing.py
│   │   ├── responses.py   # Standard ApiResponse<T> JSON envelope
│   │   └── exceptions.py  # Domain errors & safe 404/500 handlers
│   └── modules/
│       ├── auth/          # Models, DTOs, repositories, services, views, urls, tests
│       └── profiles/      # Landing, role home dashboards, profile slug view
├── templates/             # auth/, profiles/, layouts/, partials/, errors/
├── static/                # css/, js/, media/
├── .env.example
├── requirements.txt
└── render.yaml
```

## Local Setup

1. Copy `.env.example` to `.env` and set secrets (and `DATABASE_URL` for PostgreSQL or SQLite).
2. Activate the virtual environment and install dependencies:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Run migrations and start the server:
   ```powershell
   python src/manage.py migrate
   python src/manage.py runserver
   ```
4. Run checks and tests:
   ```powershell
   python src/manage.py check
   python src/manage.py test -v 2
   ```
