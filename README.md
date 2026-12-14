# Event Management & Ticketing System (EMS)

Next.js + shadcn/ui (`frontend/`), Django REST Framework (`backend/`), PostgreSQL.

CSE 220, Principles of Software Engineering. Client: Horizon Events Pvt. Ltd.

## Team

| Name | GitHub | Branch | Role |
|---|---|---|---|
| Grace Rasaily | [Grace-Rasaily780](https://github.com/Grace-Rasaily780) | `grace_rasaily` | Scrum Master, requirements |
| Siddhartha Kohar | [siddharthakohar1-stack](https://github.com/siddharthakohar1-stack) | `siddhartha_kohar` | Design |
| Pawan Puri | [pawanpuri08](https://github.com/pawanpuri08) | `pawan_puri` | QA |

## Repository structure

| Folder | Contents |
|---|---|
| `requirements/V-x.x/` | Functional, non-functional, stakeholder analysis, gathering techniques, PRD |
| `design/V-x.x/` | UML diagrams (`.drawio` and `.png`) |
| `testing/V-x.x/` | Test cases and test matrix |
| `project-management/` | Product backlog, sprint tasks, Gantt chart, Trello screenshots |
| `backend/`, `frontend/` | Application code |

Commit messages start with an artifact ID, for example `[US-01] Add registration page`.

## Run

```sh
cp .env.example .env   # first time only; set DJANGO_SECRET_KEY
docker compose up -d

cd backend
uv run --env-file ../.env python manage.py migrate
uv run --env-file ../.env python manage.py runserver

# second terminal
cd frontend
npm install
npm run dev
```

App: http://localhost:3000. Django admin: http://localhost:8000/admin/ (create a login with `createsuperuser`). Approve organizers there: Users, select, then the "Approve organizers" action. Verification and reset emails print in the Django terminal.

## Test

```sh
cd backend && uv run --env-file ../.env python manage.py test
```
