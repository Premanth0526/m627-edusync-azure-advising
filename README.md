# EduSync: Cloud-Based Student Appointment & Academic Advising Management System

EduSync is a Flask web application prototype based on the M627 project report. It supports three roles: students, faculty advisors and department administrators. Students browse and book 30-minute advising slots, advisors publish availability and add consultation notes, and administrators view department-level appointment statistics.

## Important implementation note

This repository provides a working local application and an Azure deployment scaffold. The local version uses SQLite so it can be run and demonstrated without an Azure subscription. The report's target architecture names Azure App Service, Azure Cosmos DB, Microsoft Entra ID, Azure Key Vault, Azure Blob Storage, Azure Monitor and Application Insights. Those cloud services are **not automatically provisioned or connected** by running this local app. Do not claim that Azure deployment, Entra SSO, Key Vault integration, Blob SAS uploads or Application Insights telemetry are live unless you configure and verify them in your own Azure account.

The booking operation uses a database transaction and a conditional update on the slot's version and booked state. SQLite's `BEGIN IMMEDIATE` serializes writers in this local prototype, preventing two local requests from successfully booking the same slot. A production Cosmos DB implementation should use document `_etag` conditional writes as described in the report.

## Features

- Role-based student, advisor and admin dashboards.
- Student appointment booking and cancellation.
- Advisor availability management in 30-minute increments.
- Advisor consultation notes.
- Admin counts and recent appointment overview.
- JSON availability endpoint at `/api/availability`.
- Password hashes, parameterized SQL, session authentication and server-side role checks.
- Demo seed data and automated tests.
- GitHub Actions workflow and Azure Bicep starter template.

## Run locally

Requires Python 3.10 or newer.

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python app.py
```

Open http://127.0.0.1:5000

### Demo accounts

| Role | Email | Password |
|---|---|---|
| Student | `student@edusync.local` | `Student123!` |
| Second student | `student2@edusync.local` | `Student123!` |
| Advisor | `advisor@edusync.local` | `Advisor123!` |
| Administrator | `admin@edusync.local` | `Admin123!` |

These are demonstration credentials only. Disable demo seeding and replace credentials before any public deployment. Set a strong `FLASK_SECRET_KEY`.

## Project structure

```text
edusync/
├── app.py                  # Flask routes, authentication and role checks
├── database.py             # SQLite schema, seed data and safe booking transaction
├── templates/              # Student, advisor, admin and login screens
├── static/style.css        # Responsive interface styling
├── tests/test_app.py       # Basic automated tests
├── infra/main.bicep        # Azure resource starter template
├── .github/workflows/      # CI test and optional App Service deployment
├── requirements.txt
├── Procfile
├── runtime.txt
└── README.md
```

## Main workflows

1. Sign in as a student and choose **Book an appointment**.
2. Select an open 30-minute slot and enter a consultation topic.
3. Sign out and sign in as the advisor to see the booking and add notes.
4. Sign in as the administrator to view counts and recent appointments.
5. Sign in as the advisor and add another future availability slot.

## Run tests

```bash
python -m pytest -q
```

## Azure deployment path

1. Create an Azure subscription/resource group.
2. Review and deploy `infra/main.bicep`. Check current Azure pricing and free-tier eligibility in your region before creating resources; quotas and eligibility can change.
3. Configure an Azure App Service Linux Python web app for Python 3.11.
4. Set `FLASK_SECRET_KEY` and `SEED_DEMO_DATA=false` in App Service configuration.
5. Replace the local SQLite persistence with a Cosmos DB repository using partition keys and `_etag`/`If-Match` conditional writes before running multiple production instances. SQLite is not a suitable shared database for scaled-out App Service instances.
6. Configure Microsoft Entra ID authentication and enforce issuer, audience, signature, expiry and role claims on the server. The included login is a demo login, not institutional SSO.
7. Store secrets in Key Vault and use the App Service managed identity. Never commit credentials.
8. Add Blob Storage upload/download handling with short-lived, permission-scoped SAS tokens if document attachments are required.
9. Configure Application Insights / Azure Monitor and verify telemetry, alerts and health checks.
10. Configure the GitHub Actions secrets described below and verify a successful deployment in Azure.

### GitHub Actions deployment secrets

The workflow runs tests on pushes and pull requests. Deployment runs only when the repository secret `AZURE_WEBAPP_PUBLISH_PROFILE` is configured. Add:
- `AZURE_WEBAPP_NAME`: your App Service name
- `AZURE_WEBAPP_PUBLISH_PROFILE`: publish profile XML downloaded from your App Service

For stronger production security, prefer workload identity federation/OIDC over publish-profile credentials.

## API

`GET /api/availability` requires a signed-in user and returns open slots as JSON. Optional query parameter: `advisor_id`.

## Security and limitations

- Demo password accounts are for local coursework demonstration only.
- No production Entra ID integration is included.
- No real Cosmos DB, Key Vault, Blob Storage or Application Insights connection is enabled by default.
- SQLite is local single-instance persistence; it is not distributed storage.
- The demo login uses Flask sessions. Configure HTTPS, secure cookie settings, CSRF protection, rate limiting, robust audit logging and institutional identity before production use.
- Consultation notes are visible to the relevant advisor and are not exposed in the student dashboard.
- The project is an academic prototype, not a production-ready student records system.
