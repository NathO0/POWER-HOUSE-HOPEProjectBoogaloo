# HOPE Project

> An information management website developed through four sprints as a collaborative college project.

## Overview

HOPE Project is a full-stack web application that demonstrates database-driven information management, account security, role-based access, and modular web application design.

The repository contains the frontend, Flask backend, PostgreSQL/Supabase database resources, migrations, test data documentation, and project instructions.

## Features

- User registration and approval workflow
- Secure sign-in and password reset
- Admin and superadmin account management
- Role-based and module-based permissions
- Customer management
- Audit logging for permission changes
- Search, filtering, sorting, and paging
- Optional SMTP email delivery
- Protected `main` branch workflow

## Tech Stack

| Area | Technology |
|---|---|
| Programming language | Python |
| Web framework | Flask |
| Database | PostgreSQL / Supabase |
| Frontend | HTML, CSS, JavaScript |
| Password security | bcrypt |
| Environment configuration | python-dotenv |

## Repository Structure

| Directory or file | Description |
|---|---|
| `app/` | Flask application, routes, permissions, templates, and static assets |
| `db/` | Database migrations and administrative scripts |
| `supabase/` | Supabase configuration and database resources |
| `DBAdminMarkDowns/` | Database guides and sprint test-data assumptions |
| `design/` | Design resources and planning assets |
| `docs/` | Project documentation |
| `DEV_README.md` | Setup, application, API, testing, and developer documentation |
| `requirements.txt` | Python dependencies |
| `.env.example` | Example environment configuration |

## Getting Started

### Prerequisites

- Python 3
- PostgreSQL or Supabase database access
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/Ras-cymk/POWER-HOUSE-HOPEProject.git
cd POWER-HOUSE-HOPEProject
```

### 2. Create a Virtual Environment

**Windows — Git Bash:**

```bash
python -m venv .venv
source .venv/Scripts/activate
```

**macOS / Linux:**

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy the example file:

```bash
cp .env.example .env
```

Configure `.env` with the database connection and application settings.

Required application settings include:

- `DATABASE_URL`
- `SECRET_KEY`
- `APP_BASE_URL`
- `SET_PASSWORD_PATH`

> Never commit `.env` files, credentials, passwords, or secret keys.

### 5. Apply Database Migrations

```bash
python db/migrate.py up
```

To check migration status:

```bash
python db/migrate.py status
```

### 6. Run the Application

```bash
flask --app app run --debug
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in a browser.

## Documentation

- [Developer Guide](DEV_README.md) — setup, accounts, modules, API, and manual testing
- [Database Administration Guide](DBAdminMarkDowns/DB_ADMIN_README.md) — database setup and maintenance
- [Sprint 2 Test-Data Assumptions](DBAdminMarkDowns/SPRINT2_TEST_DATA_ASSUMPTIONS.md)
- [Sprint 3 Test-Data Assumptions](DBAdminMarkDowns/SPRINT3_TEST_DATA_ASSUMPTIONS_S3-DBA-05.md)

## Development Workflow

The repository follows a protected-branch and pull-request workflow.

1. The `main` branch is protected.
2. Create a separate branch for each task.
3. Make and test the required changes.
4. Complete the pull-request template.
5. Include the task ID, for example `S1-DEV-02`.
6. Request approval from a teammate.
7. Merge only after the pull request has been approved.

> One task should have one pull request.

### Creating a Branch

```bash
git checkout main
git pull origin main
git checkout -b feature/your-task-id
```

### Committing and Pushing Changes

```bash
git add <changed-files>
git commit -m "S1-DEV-02: describe the change"
git push -u origin feature/your-task-id
```

Open a pull request targeting `main` after pushing the branch.

## Testing

Development and manual testing instructions are provided in [DEV_README.md](DEV_README.md). Test accounts should use clearly identifiable `test_` email addresses, and test actions should not affect teammates' accounts.

## Security Guidelines

- Do not commit secrets or database credentials.
- Use an environment-specific `.env` file for local configuration.
- Keep SMTP application passwords private.
- Issue password links only to their intended account holders.
- Follow the role and permission restrictions implemented in the application.

## Contributors and Roles

This project is developed collaboratively through assigned sprint tasks. Team roles may include development, database administration, testing, documentation, design, and Scrum Master responsibilities.

For GitHub access, protected branch rules, pull requests, or issue templates, contact the Scrum Master.


## Credits

The HOPE website was built by the POWER-HOUSE team listed above:

- Jhuzt Reinz Dumalag (Developer)
- Mark Akira Despi (UI/UX Designer)
- Nathaniel Ong (DB Admin)
- Michael Angelo Sibulo (Tester)
- Russ Brian Vestil (Scrum Master)
