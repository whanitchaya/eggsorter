# Egg Sorter Refactor Notes

## Overview

- [Goal](#goal)
- [Backend Structure](#backend-structure)
- [Performance Improvements](#performance-improvements)
- [Frontend And Templates](#frontend-and-templates)
- [Dashboard Simplification](#dashboard-simplification)
- [Deployment And Security](#deployment-and-security)
- [Tests](#tests)
- [New Files](#new-files)
- [Behavior Notes](#behavior-notes)
- [How To Verify](#how-to-verify)
- [Suggested Next Improvements](#suggested-next-improvements)

## Goal

[Overview](#overview)

Refactor the Egg Sorter Django project so it performs better on larger data, is easier to maintain, and is easier to extend with future dashboard, import, and profile features.

## Backend Structure

[Overview](#overview)

- Added `eggs/constants.py` for shared egg size choices, register mapping, dashboard limits, and import limits.
- Added `eggs/services.py` to move dashboard query logic and Modbus command generation out of `views.py`.
- Simplified `eggs/views.py` so each view handles request flow only, while reusable business/query logic lives in service functions.
- Refactored `eggs/forms.py` to centralize common field styling and add `EggFilterForm`.
- Refactored `eggs/admin.py` to use `list_select_related`, search fields, and annotated egg counts for better admin performance.

## Performance Improvements

[Overview](#overview)

- Added dashboard pagination. The egg table now loads 25 rows per page instead of rendering every egg row at once.
- Added dashboard filters for search text, egg size, and coop. This lets users narrow large datasets before rendering.
- Limited the big-egg list to the latest 12 rows instead of rendering every big egg.
- Added database indexes for common dashboard/admin query patterns:
  - `Egg.created_at`
  - `Egg.size + created_at`
  - `Egg.coop + created_at`
  - `ImportBatch.imported_at`
  - `ImportBatch.source_name + imported_at`
- Changed `ChickenCoop.__str__()` so it no longer counts eggs every time a coop is displayed. This avoids hidden N+1 count queries in forms/admin lists.

## Frontend And Templates

[Overview](#overview)

- Added `eggs/templates/base.html` as the shared layout.
- Updated dashboard, Modbus, login, profile, edit-profile, and about pages to extend the shared base template.
- Removed duplicated HTML head/font/Tailwind/message layout from individual templates.
- Added pagination controls and filter inputs to the dashboard UI.
- Improved profile links with `rel="noopener noreferrer"` for external websites.
- Added a reusable dashboard navigation template tag and shared sidebar partial.
- Replaced duplicated dashboard header links with Thai-language sidebar navigation.
- Added a persistent collapsible desktop sidebar and an accessible mobile drawer.
- Expanded shared dark-theme tokens and made browser-storage access fail safely.

## Dashboard Simplification

[Overview](#overview)

- Removed the egg-code input from the dashboard add form.
- Added automatic egg-code generation in `EggForm.save()`.
- Simplified the dashboard summary from four cards to three cards.
- Renamed the main table to "รายการไข่ล่าสุด" so it reads more like daily work than a database table.
- Removed the egg-code column from the main dashboard table.
- Kept egg codes in the database for admin/import/search workflows.
- Updated dashboard copy so users only need to choose coop and egg size when saving a new item.
- Updated the home dashboard to extend the shared base layout and use the same responsive navigation shell.

## Deployment And Security

[Overview](#overview)

- Pinned all dependencies in `requirements.txt` to make builds repeatable.
- Expanded `.gitignore` for local databases, virtualenvs, static/media output, logs, env files, certificates, dumps, and data exports/imports.
- Added optional production security environment variables:
  - `SECURE_SSL_REDIRECT`
  - `SECURE_HSTS_SECONDS`
  - `SECURE_HSTS_INCLUDE_SUBDOMAINS`
  - `SECURE_HSTS_PRELOAD`
- Updated `.env.example` with those production security flags.
- Removed the unused placeholder `myapp` application and empty top-level test package.
- Updated build and test helpers to target the active `eggs` app only.
- Added a Python 3.12+ compatibility check and isolated `uv` fallback to `build.sh`.

## Tests

[Overview](#overview)

- Existing tests were kept.
- Added dashboard pagination coverage.
- Added dashboard search/size filter coverage.
- Updated dashboard rendering assertions for the localized shared navigation.

## New Files

[Overview](#overview)

- `FIX.md`
- `eggs/constants.py`
- `eggs/services.py`
- `eggs/templates/base.html`
- `eggs/templates/includes/dashboard_sidebar.html`
- `eggs/templatetags/dashboard_nav.py`
- `eggs/migrations/0005_alter_egg_options_egg_egg_created_at_idx_and_more.py`

## Behavior Notes

[Overview](#overview)

- The dashboard table now shows a page object instead of the full queryset.
- `all_eggs` is still available in the template context for compatibility, but it now contains only the current page.
- The big-egg section shows recent big eggs only; the total big-egg count still reflects all matching rows.
- `ChickenCoop.__str__()` now returns only the coop name. If a page needs egg counts, annotate counts explicitly instead of relying on `__str__()`.

## How To Verify

[Overview](#overview)

Run:

```bash
python manage.py makemigrations --check --dry-run
python manage.py check
python manage.py test
```

Verified during refactor:

```text
manage.py check: passed
makemigrations --check --dry-run: passed
manage.py test: 23 tests passed
```

Note: tests may show a WhiteNoise warning if `staticfiles/` has not been created yet. It is generated during deploy by `python manage.py collectstatic --no-input`.

## Suggested Next Improvements

[Overview](#overview)

- Replace Tailwind CDN with a compiled static CSS pipeline for production.
- Move Modbus server settings in `run_modbus_server.py` to command arguments and structured logging.
- Add date range filters and CSV export to the dashboard when reporting requirements grow.
