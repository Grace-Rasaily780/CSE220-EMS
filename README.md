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

## Contributing

`main` holds the application code and this README. Each member adds their own folders on their own branch (see Team table) and opens a pull request to `main`; a teammate reviews and merges it. Do not push to `main` directly.

| Member | Adds |
|---|---|
| Grace Rasaily | `requirements/`, `project-management/`, `report/` |
| Siddhartha Kohar | `design/`, `presentation/` |
| Pawan Puri | `testing/` |

Set your own identity before committing: `git config user.name "Your Name"` and `git config user.email "<your GitHub email>"`. Never commit `.env`.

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

Gate staff: in Django admin set the user's role to Gate staff, then add them under "Gate staff" on the event.

24-hour reminders: run `uv run --env-file ../.env python manage.py send_reminders` hourly (cron) from `backend/`.

Payments are simulated: any 16-digit card or 10-digit wallet number succeeds, except numbers ending `0002`, which are declined.

## Test

```sh
cd backend && uv run --env-file ../.env python manage.py test
```
