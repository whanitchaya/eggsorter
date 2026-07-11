# Egg Sorter

## Overview

Egg Sorter is a Django web application for recording, reviewing, and importing chicken egg sorting data. It supports manual egg entry, coop management, user profiles, CSV imports, Modbus RTU/RS485 import workflows, import history, and Django admin operations.

Navigator:

- [Project Purpose](#project-purpose)
- [Architecture](#architecture)
- [Directory Structure](#directory-structure)
- [Installation](#installation)
- [Environment Setup](#environment-setup)
- [Configuration](#configuration)
- [Usage Examples](#usage-examples)
- [Features](#features)
- [Modules and URLs](#modules-and-urls)
- [Dependencies](#dependencies)
- [Development and Debugging](#development-and-debugging)
- [Testing and Verification](#testing-and-verification)
- [Known Issues](#known-issues)
- [Build and Deployment](#build-and-deployment)
- [Troubleshooting](#troubleshooting)
- [Future Improvements](#future-improvements)
- [License](#license)

## Project Purpose

[Overview](#overview)

Egg Sorter is designed for a farm or egg sorting station that needs a lightweight web system to:

- Store eggs by unique code, size, coop, and creation time.
- Track chicken coop capacity and current egg counts.
- Let authenticated users manually add new egg records.
- Import egg data from CSV files.
- Import egg count deltas from Modbus RTU holding registers.
- Listen to a network/HTTP data source and append CSV-style rows to `data_flow.log`.
- Show dashboard summaries for total eggs, large eggs, coop count, size distribution, and recent imports.
- Maintain profile data for operators.
- Prepare for production deployment on platforms such as Render, Railway, or a VPS.

The application currently has no public REST API. It exposes Django-rendered HTML views and management commands.

## Architecture

[Overview](#overview)

The project uses a conventional Django architecture:

- `eggsorter` is the Django project package. It owns settings, URL bootstrap, WSGI/ASGI entrypoints, environment parsing, and logging configuration.
- `eggs` is the primary domain app. It owns egg, coop, profile, and import history models; forms; views; dashboard services; admin configuration; templates; tests; and management commands.
- SQLite is the default development database. `DATABASE_URL` can switch the app to PostgreSQL or another database supported by `dj-database-url`.
- WhiteNoise serves collected static assets in production.
- Gunicorn is the production WSGI server.

Request flow:

1. `eggsorter/urls.py` routes all non-admin traffic into `eggs/urls.py`.
2. `eggs/urls.py` maps login, logout, profile, dashboard, about, and Modbus pages.
3. `eggs/views.py` handles authentication, form submission, messages, and template rendering.
4. `eggs/services.py` builds dashboard and Modbus page context.
5. `eggs/models.py` persists coops, eggs, import batches, and user profiles.

Operational flow:

1. `build.sh` installs requirements, collects static files, and runs migrations.
2. `Procfile` starts Gunicorn with `eggsorter.wsgi:application`.
3. `.env.example` documents runtime environment variables.
4. `scripts/run_tests.sh` and `scripts/check_project.sh` provide repeatable local verification commands.

## Directory Structure

[Overview](#overview)

```text
.
├── .env.example                    # Central environment variable template
├── .gitignore                      # Runtime, secret, cache, and generated file ignores
├── Procfile                        # Gunicorn process definition
├── README.md                       # Main project documentation
├── README_DEPLOY_TH.md             # Existing Thai deployment notes
├── build.sh                        # Production build script
├── run.sh                          # Local development runner
├── runtime.txt                     # Deployment Python runtime hint
├── debug/                          # Local debugging workspace
├── deploy/
│   └── render.yaml.example         # Render deployment placeholder
├── eggs/                           # Main Django domain app
│   ├── management/commands/        # CSV, Modbus, and dev-admin commands
│   ├── migrations/                 # Database migrations
│   ├── templates/                  # HTML templates
│   ├── templatetags/               # Shared dashboard navigation template tags
│   ├── admin.py                    # Django admin setup
│   ├── constants.py                # Egg size and dashboard constants
│   ├── forms.py                    # Django forms
│   ├── models.py                   # Domain models
│   ├── services.py                 # Dashboard/context business logic
│   ├── tests.py                    # App test suite
│   ├── urls.py                     # App routes
│   └── views.py                    # HTML view handlers
├── eggsorter/                      # Django project package
│   ├── env.py                      # Environment parsing helpers
│   ├── logging_config.py           # Central logging configuration
│   ├── settings.py                 # Django settings
│   ├── urls.py                     # Root URL config
│   ├── asgi.py
│   └── wsgi.py
├── logs/                           # Runtime logs; contents ignored except .gitkeep
├── scripts/
│   ├── check_project.sh            # Compile and test helper
│   └── run_tests.sh                # Django test helper
├── manage.py
└── requirements.txt
```

Runtime/generated directories such as `.venv/`, `db.sqlite3`, `staticfiles/`, `media/`, log files, and debug artifacts are ignored by Git.

## Installation

[Overview](#overview)

Requirements:

- Python 3.12 or newer. `runtime.txt` currently points to Python 3.14.6.
- `pip`
- Optional but recommended: `uv`
- PostgreSQL for production, or SQLite for local development.

Install with a standard virtual environment:

```bash
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If Python 3.14 is not installed but `uv` is available, use:

```bash
uv run --isolated --no-project --python 3.14 --with-requirements requirements.txt python manage.py check
```

Create local database tables:

```bash
python manage.py migrate
```

Create a development admin user:

```bash
python manage.py ensure_dev_admin --username admin --password admin --update-existing
```

Start the local server:

```bash
./run.sh
```

Then open:

```text
http://127.0.0.1:8000/
```

## Environment Setup

[Overview](#overview)

Copy the example environment file before local customization:

```bash
cp .env.example .env
```

The current settings module reads directly from process environment variables. If you use a local `.env` file, load it with your shell, hosting platform, process manager, or a deployment tool. The project does not currently install `python-dotenv`.

Important local defaults:

- `DEBUG=True` is used automatically when the `RENDER` environment variable is absent.
- SQLite is used when `DATABASE_URL` is absent.
- The development secret key is used only when `DEBUG=True`.
- Media files are served by Django only in debug mode.

## Configuration

[Overview](#overview)

Core environment variables:

| Variable | Purpose | Example |
| --- | --- | --- |
| `SECRET_KEY` | Django signing/encryption secret. Required when `DEBUG=False`. | `change-this-to-a-long-random-value` |
| `DEBUG` | Enables development behavior. | `False` |
| `ALLOWED_HOSTS` | Comma-separated allowed hostnames. | `your-app.onrender.com,yourdomain.com` |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated HTTPS origins allowed for CSRF-protected POSTs. | `https://yourdomain.com` |
| `DATABASE_URL` | Database connection string. | `postgres://USER:PASSWORD@HOST:PORT/DBNAME` |
| `SECURE_SSL_REDIRECT` | Redirect HTTP to HTTPS in Django. | `True` |
| `SECURE_HSTS_SECONDS` | HSTS duration once HTTPS is fully confirmed. | `31536000` |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | Apply HSTS to subdomains. | `True` |
| `SECURE_HSTS_PRELOAD` | Enables HSTS preload flag. | `False` |
| `LOG_LEVEL` | Root, Django, and app logging level. | `INFO` |
| `LOG_DIR` | Directory for `app.log`. | `logs` |

Local runner variables:

| Variable | Purpose | Default |
| --- | --- | --- |
| `HOST` | Local bind host for `run.sh`. | `127.0.0.1` |
| `PORT` | Local bind port for `run.sh`. | `8000` |
| `PYTHON_BIN` | Python used to create `.venv`. | `python3` |
| `VENV_DIR` | Local virtual environment path. | `.venv` |
| `SKIP_INSTALL` | Skip dependency installation in `run.sh`. | `0` |
| `SKIP_MIGRATE` | Skip migrations in `run.sh`. | `0` |
| `RUN_COLLECTSTATIC` | Collect static files before local run. | `0` |
| `CREATE_DEV_ADMIN` | Create/update dev admin user. | `1` |
| `DEV_ADMIN_USERNAME` | Dev admin username. | `admin` |
| `DEV_ADMIN_PASSWORD` | Dev admin password. | `admin` |

## Usage Examples

[Overview](#overview)

Run the development server:

```bash
./run.sh
```

Run tests:

```bash
./scripts/run_tests.sh
```

Run syntax and test checks:

```bash
./scripts/check_project.sh
```

Create or reset a development admin:

```bash
python manage.py ensure_dev_admin --username admin --password admin --update-existing
```

Import eggs from CSV:

```bash
python manage.py import_eggs_from_csv /path/to/eggs.csv
```

CSV columns:

- Required: `code`
- Required one of: `size`, `weight`
- Optional coop reference: `coop`, `coop_name`, or `coop_id`

Example CSV:

```csv
code,size,coop
CSV-001,1,1
CSV-002,3,เล้าที่ 1
```

Create missing coops during import:

```bash
python manage.py import_eggs_from_csv /path/to/eggs.csv --create-coops
```

Import Modbus RTU counter deltas:

```bash
python manage.py import_eggs_from_modbus \
  --port /dev/ttyUSB0 \
  --slave-id 1 \
  --start-register 0 \
  --count 7 \
  --baudrate 9600 \
  --parity N \
  --stopbits 1 \
  --interval 2.0
```

Run the Modbus server simulator/data publisher command:

```bash
python manage.py run_modbus_server --port /dev/ttyUSB0 --slave-id 1
```

Listen to the default network data source and write to `data_flow.log`:

```bash
./scripts/listen_data_flow.sh
```

Read once for testing:

```bash
./scripts/listen_data_flow.sh --once
```

Use a future IP or network URL:

```bash
SOURCE_URL=192.168.1.200 OUTPUT=data_flow.log INTERVAL=2 ./scripts/listen_data_flow.sh
```

## Features

[Overview](#overview)

Authentication:

- The root URL (`/`) renders Django's login view.
- Authenticated users are redirected away from login.
- `/logout/` logs users out.
- Dashboard, profile, profile editing, and Modbus pages require login.

Egg dashboard:

- URL: `/eggs/`
- Allows authenticated users to create egg records.
- Generates unique egg codes automatically with an `EG` prefix.
- Displays paginated egg rows.
- Supports filtering by search text, egg size, and coop.
- Shows total egg count, filtered count, large egg count, coop count, size summary, recent large eggs, and recent import batches.
- Shares a Thai-language navigation sidebar with the home dashboard.
- Uses a collapsible, icon-only desktop state that is saved in browser storage.
- Uses an accessible mobile drawer with backdrop, Escape-key close behavior, and focus restoration.

Home dashboard:

- URL: `/home/`
- Summarizes the latest SD-card data by egg size, tray count, average weight, total weight, and percentage.
- Uses the same responsive sidebar and mobile top bar as the egg dashboard.

Theme behavior:

- Supports light and dark themes, defaulting to the operating-system preference when no choice has been saved.
- Saves the selected theme in browser storage when storage is available.
- Uses shared dark-theme color tokens for dashboard surfaces, borders, text, controls, and charts.

Egg size model:

- Egg sizes use Thai labels from size 0 through 6.
- Size 0 is 70g and above.
- Size 6 is below 45g.
- The application treats sizes 0, 1, and 2 as large eggs for dashboard summaries.

Chicken coops:

- Coops have a unique name, description, and maximum capacity.
- Admin lists include a computed egg count per coop.
- Egg records can be linked to a coop or left unassigned.

Profiles:

- URL: `/profile/`
- Each user gets a one-to-one profile on demand.
- Profiles support full name, avatar, bio, website, and assigned coop number.
- URL `/profile/edit/` updates editable profile fields.

CSV import:

- Management command: `import_eggs_from_csv`
- Validates required headers.
- Accepts direct egg size or derives size from weight.
- Skips duplicate egg codes.
- Can create missing coops when `--create-coops` is passed.
- Writes an `ImportBatch` summary with status, totals, and notes.

Modbus import:

- Management command: `import_eggs_from_modbus`
- Reads holding registers from Modbus RTU/RS485.
- Uses the first read as a baseline unless `--import-current` is passed.
- Creates eggs only for positive counter deltas.
- Ignores counter resets where the current value is lower than the previous value.
- Records import batches when records are created, skipped, or errored.

Modbus page:

- URL: `/modbus/`
- Generates a ready-to-copy `import_eggs_from_modbus` command from form settings.
- Shows register mapping for egg sizes 0 through 6.
- Shows recent Modbus import batches.

Modbus server command:

- Management command: `run_modbus_server`
- Exposes live counts through a Modbus serial server.
- Defaults remain `/dev/ttyUSB0`, slave ID `1`, baudrate `9600`, parity `N`, stop bits `1`, byte size `8`, and timeout `1.0`.
- Connection settings can now be passed as command arguments.

Network data-flow listener:

- Management command: `listen_data_flow`
- Defaults to `http://192.168.1.162/get-sd-data`, the CSV-like endpoint discovered from the device page.
- Accepts a full URL or bare IP address for future devices.
- Polls the source on an interval and appends CSV-style rows to `data_flow.log`.
- Supports `--once` and `--max-reads` for debugging.
- Stores metadata columns followed by parsed CSV-like source values.

Django admin:

- URL: `/admin/`
- Admin models: `ChickenCoop`, `Egg`, `Profile`, and `ImportBatch`.
- Egg admin supports search and filtering by size and coop.
- Import batch admin is read-only for audit fields.

Logging:

- Console and rotating file logging are configured centrally.
- Default log file: `logs/app.log`.
- `LOG_LEVEL` and `LOG_DIR` can be changed by environment variables.

## Modules and URLs

[Overview](#overview)

URL routes:

| URL | Name | Purpose |
| --- | --- | --- |
| `/` | `login` | Login page |
| `/logout/` | `logout` | Logout endpoint |
| `/eggs/` | `egg_report` | Dashboard and manual egg entry |
| `/modbus/` | `modbus` | Modbus import command helper |
| `/profile/` | `profile` | User profile page |
| `/profile/edit/` | `edit_profile` | Profile edit page |
| `/about/` | `about` | About page |
| `/admin/` | n/a | Django admin |

Important modules:

| Module | Description |
| --- | --- |
| `eggs/models.py` | Defines `ChickenCoop`, `Egg`, `ImportBatch`, and `Profile`. |
| `eggs/forms.py` | Defines profile, egg creation, dashboard filter, and Modbus settings forms. |
| `eggs/services.py` | Builds dashboard and Modbus page context, including filters and generated command text. |
| `eggs/views.py` | Handles login-protected page rendering and form submission. |
| `eggs/admin.py` | Configures Django admin list displays, filters, search, and read-only audit fields. |
| `eggs/constants.py` | Centralizes egg size choices and dashboard limits. |
| `eggs/management/commands/import_eggs_from_csv.py` | Imports CSV data into egg records and import history. |
| `eggs/management/commands/import_eggs_from_modbus.py` | Reads Modbus counters and imports positive count deltas. |
| `eggs/management/commands/run_modbus_server.py` | Runs a serial Modbus server backed by live database counts. |
| `eggs/management/commands/listen_data_flow.py` | Polls an HTTP/network source and writes CSV-style rows to `data_flow.log`. |
| `eggs/management/commands/ensure_dev_admin.py` | Creates or updates a local superuser for development. |
| `eggs/data_flow.py` | Reusable URL normalization, payload parsing, HTTP polling, and CSV log append helpers. |
| `eggsorter/env.py` | Central environment parsing helpers. |
| `eggsorter/logging_config.py` | Central logging configuration builder. |
| `eggsorter/settings.py` | Django settings and deployment configuration. |

## Dependencies

[Overview](#overview)

Pinned dependencies in `requirements.txt`:

| Package | Purpose |
| --- | --- |
| `Django` | Web framework |
| `asgiref` | Async support used by Django |
| `dj-database-url` | Parses `DATABASE_URL` into Django database config |
| `gunicorn` | Production WSGI server |
| `whitenoise` | Static file serving in production |
| `brotli` | Static compression support |
| `pillow` | Image handling for profile avatars |
| `psycopg2-binary` | PostgreSQL database adapter |
| `pymodbus` | Modbus RTU client/server support |
| `pyserial` | Serial port support for Modbus RTU |
| `sqlparse` | SQL formatting/parsing used by Django |
| `packaging` | Version/package utility dependency |

## Development and Debugging

[Overview](#overview)

Development infrastructure now includes:

- `logs/` for runtime logs.
- `debug/` for local debugging notes and artifacts.
- `scripts/run_tests.sh` for repeatable test execution.
- `scripts/check_project.sh` for syntax compilation plus tests.
- `eggsorter/env.py` for centralized environment parsing.
- `eggsorter/logging_config.py` for centralized logging.
- `deploy/render.yaml.example` for future Render deployment setup.

Use `debug/` for temporary local artifacts. Git ignores debug contents except the workspace README.

Use `logs/app.log` for local application logs. Git ignores log contents except `logs/.gitkeep`.

## Testing and Verification

[Overview](#overview)

Executed checks:

```bash
python3 -m compileall eggs eggsorter manage.py
```

Result:

```text
Passed. All project Python modules compiled successfully.
```

```bash
uv run --isolated --no-project --python 3.14 \
  --with-requirements requirements.txt \
  python manage.py test eggs
```

Result:

```text
Ran 23 tests
OK
System check identified no issues (0 silenced).
```

Project verification helper:

```bash
./scripts/check_project.sh
```

This compiles the project modules and runs the `eggs` test suite. It uses the configured local Python when compatible and otherwise falls back to an isolated `uv` Python 3.14 environment.

Migration drift check:

```bash
python manage.py makemigrations --check --dry-run
```

Result:

```text
No changes detected
```

Deployment check with default local environment:

```bash
python manage.py check --deploy
```

Result:

```text
6 warnings with local defaults: HSTS disabled, SSL redirect disabled, development SECRET_KEY,
SESSION_COOKIE_SECURE false, CSRF_COOKIE_SECURE false, and DEBUG true.
```

These deployment warnings are expected when running with local development defaults. They must be resolved in production by setting `DEBUG=False`, a strong `SECRET_KEY`, HTTPS settings, secure cookies, and appropriate host/origin values.

Covered by automated tests:

- Egg model creation.
- Login protection for dashboard and Modbus pages.
- Manual egg creation with generated code.
- Dashboard pagination.
- Dashboard search and size filtering.
- Modbus page command generation.
- CSV import success path.
- CSV weight-to-size import.
- CSV duplicate-code skip behavior.
- Modbus delta import creation.
- Modbus counter reset handling.
- Development admin creation command.

Not fully covered by automated tests:

- Browser rendering/layout of all templates.
- Actual serial Modbus hardware connectivity.
- Production web server behavior behind a real reverse proxy.
- PostgreSQL runtime behavior with a live production database.
- Avatar upload behavior with real media storage.

## Known Issues

[Overview](#overview)

1. The existing local `.venv/bin/python` and `.venv/bin/python3` files are broken launcher stubs pointing to `python3.14`, which is not installed on the base system. Running `.venv/bin/python manage.py test` fails with shell errors.

2. The base system Python is `Python 3.10.12` and does not have Django installed. The project pins Django 6, so use Python 3.12+ or `uv --python 3.14`.

3. Running `uv` inside the repo can detect the broken `.venv`. The provided `scripts/run_tests.sh` avoids this by running `uv` from `/tmp` with an explicit app test label when the local venv is not usable.

4. `python manage.py check --deploy` reports security warnings with default local settings. This is expected for development and must be fixed through production environment variables before public deployment.

5. The Modbus import and server commands are tested at the business-logic level, but real RS485/serial hardware behavior was not verified in this environment.

6. No license file is present, so reuse/distribution terms are undefined.

## Build and Deployment

[Overview](#overview)

Generic production build:

```bash
./build.sh
```

`build.sh` performs:

1. Selects `PYTHON_BIN` (default `python3`) when it is Python 3.12 or newer.
2. Upgrades `pip` and installs dependencies from `REQUIREMENTS_FILE` (default `requirements.txt`).
3. Falls back to an isolated `uv` Python environment when the configured Python is missing or too old.
4. Creates the generated `staticfiles/` and `media/` directories.
5. Collects static files and runs database migrations.

The fallback Python version defaults to 3.14 and can be changed with `PYTHON_VERSION`.

Production start command:

```bash
gunicorn eggsorter.wsgi:application
```

The same command is defined in `Procfile`:

```text
web: gunicorn eggsorter.wsgi:application
```

Minimum production environment:

```bash
SECRET_KEY=<long-random-secret>
DEBUG=False
ALLOWED_HOSTS=your-app.example.com
CSRF_TRUSTED_ORIGINS=https://your-app.example.com
DATABASE_URL=postgres://USER:PASSWORD@HOST:PORT/DBNAME
SECURE_SSL_REDIRECT=True
SECURE_HSTS_SECONDS=31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS=True
SECURE_HSTS_PRELOAD=False
LOG_LEVEL=INFO
```

Render preparation:

- Use `deploy/render.yaml.example` as a starting point.
- Set secrets in the Render dashboard instead of committing them.
- Confirm Render supports the Python version in `runtime.txt`.
- Attach a PostgreSQL database and expose its connection string as `DATABASE_URL`.

Static and media files:

- Static files are collected into `staticfiles/` and served by WhiteNoise.
- Media uploads go to `media/` locally.
- For production, consider moving media to object storage such as S3-compatible storage.

## Troubleshooting

[Overview](#overview)

Broken local virtual environment:

```bash
rm -rf .venv
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

If Python 3.14 is unavailable:

```bash
./scripts/run_tests.sh
```

The script can use `uv` to download and run a compatible Python.

No Django module found:

```bash
python -m pip install -r requirements.txt
```

Database tables missing:

```bash
python manage.py migrate
```

Cannot log in locally:

```bash
python manage.py ensure_dev_admin --username admin --password admin --update-existing
```

Static files missing in production:

```bash
python manage.py collectstatic --no-input
```

CSRF errors after deployment:

- Ensure `CSRF_TRUSTED_ORIGINS` includes full HTTPS origins.
- Example: `https://yourdomain.com`, not only `yourdomain.com`.

Host header errors after deployment:

- Add the deployed hostname to `ALLOWED_HOSTS`.

Modbus serial connection fails:

- Confirm the serial device path, for example `/dev/ttyUSB0`.
- Confirm baudrate, parity, stop bits, byte size, timeout, and slave ID.
- Confirm the OS user has permission to access the serial device.

## Future Improvements

[Overview](#overview)

Recommended next steps:

- Replace the broken local `.venv` with a fresh Python 3.12+ environment.
- Add a browser-level smoke test for login, dashboard rendering, profile editing, and Modbus page rendering.
- Add integration tests for CSV imports with malformed rows and unknown coops.
- Add mocked Modbus client tests for `_read_counts` compatibility paths.
- Add PostgreSQL CI coverage.
- Add a `pyproject.toml` with Python version metadata, formatting/linting tools, and test configuration.
- Add a CI workflow that runs compile checks, migrations checks, and Django tests.
- Move production media storage to object storage.
- Add health-check and readiness endpoints for server deployment.
- Add role-based permissions if multiple operator types are needed.
- Add audit metadata for manual egg edits/deletes if records become compliance-sensitive.
- Add API endpoints if external devices or dashboards need structured data access.

## License

[Overview](#overview)

No license file is currently included. Add a `LICENSE` file before distributing, publishing, or accepting external contributions.
