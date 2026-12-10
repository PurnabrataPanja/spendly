# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Spendly** — a Flask expense tracker built as a step-by-step course/lab project. The app is
partially scaffolded: public pages (landing, terms, privacy, login, register templates) exist,
but auth, database, and expense CRUD are unimplemented placeholders that get filled in over a
numbered sequence of steps ("Step 1 — Database Setup", "Step 3 — Logout", "Step 7 — Add expense",
etc.). Placeholders in `app.py` and `database/db.py` name the step that implements them.

## Execution Commands

```bash
# Activate the local virtualenv (Windows)
venv\Scripts\activate          # PowerShell: .\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Run the dev server (http://localhost:5001, debug on)
python app.py

# Tests (pytest + pytest-flask are installed; no tests are written yet)
pytest
pytest path/to/test_file.py::test_name
```

The app runs on **port 5001** (not 5000) with `debug=True`. There is no linter, formatter, or
build step configured.

## Architecture

- **`app.py`** — the entire application. Single `Flask(__name__)` instance, all routes declared
  here as plain functions returning `render_template(...)` or placeholder strings. No blueprints,
  no application factory, no config objects. New routes go directly in this file.
- **`templates/`** — Jinja2 templates. `base.html` is the layout every page extends; it defines the
  `title`, `head`, `content`, and `scripts` blocks and renders the shared navbar/footer. Pages
  override only `content` (and sometimes `title`/`scripts`). Templates reference endpoints by name
  via `url_for` (e.g. `url_for('register')`), so route function names are the stable interface —
  renaming a route function breaks templates.
- **`static/css/style.css`** — the single stylesheet for the whole site (landing CSS was merged
  into it). It opens with a `:root` design-token block (`--ink*`, `--paper*`, `--accent*`,
  `--danger*`, `--border*`, `--font-display`, `--max-width`, `--radius-*`).
- **`static/js/`** — `main.js` is an empty stub for future global JS. `landing.js` is the one real
  script; it implements the landing-page video modal.
- **`database/`** — `db.py` is a comment-only stub. The intended interface (per its header) is
  `get_db()` (SQLite connection with `row_factory` and foreign keys enabled), `init_db()`
  (idempotent `CREATE TABLE IF NOT EXISTS`), and `seed_db()` (sample dev data). The DB file is
  `expense_tracker.db` (gitignored).

### Current known gap

`login.html` and `register.html` submit `method="POST"` to `/login` and `/register`, but those
routes in `app.py` are GET-only and take no `methods=` argument, so submissions currently 405.
Wiring these up is part of the planned steps.

## Code Style

**Python (`app.py`)** — 4-space indent; **double-quoted strings only** (the file contains no single
quotes). Route functions are `snake_case` and grouped under banner comments:

```python
# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #
```

Use the same 66-dash banner to separate new sections. Add a route as a plain `snake_case`
function with a `@app.route` decorator; the function name *is* the endpoint name templates call.

**Templates** — 4-space indent; `{% extends "base.html" %}` on line 1, then `{% block title %}`
and `{% block content %}` in that order. Input/button attributes follow a consistent order:
`type`, `id`, `name`, `class`, `placeholder`, then boolean flags (`required`, `autofocus`), with
`data-*` and `aria-*` attributes last. Blank line between sibling elements in a section.

**CSS (`static/css/style.css`)** — kebab-case class names, prefixed by component: `hero-*`,
`nav-*`, `auth-*`, `feature-*`, `cta-*`, `footer-*`, `video-modal-*`, plus shared `btn-*`/`form-*`.
Sections are separated with `/* ----...---- */` banner comments matching the Python ones. Style
against the `:root` tokens (`var(--ink)`, `var(--accent)`, …) rather than hardcoding colors, sizes,
or radii.

**JavaScript** — no dependencies, ES5 style: an IIFE wrapped as `(function () { "use strict"; ... })()`,
`var` (not `let`/`const`), double quotes. Bind behavior through **data attributes** rather than IDs
(`data-video-modal-open` / `data-video-modal-close`, handled by one delegated `document` click
listener) so the markup stays the source of truth. Comments explain *why*, not what.

**Content** — currency is **INR** (₹) in all copy and sample data; user-facing text is English.
Brand name is "Spendly" and the `◈` glyph is the brand mark in the navbar/footer.

## Critical Constraints

- **Never read, search, or edit anything under `venv/`.** It is gitignored and excluded via
  `.claudeignore`; project-wide searches must skip it.
- **Never commit or print `.claude/settings.local.json`** — it holds a live API key in plaintext.
  Note that `.claude/` is excluded through `.git/info/exclude` (local-only, not `.gitignore`), so
  files here are invisible to git status but would be committable from a fresh clone.
- **Do not add a second stylesheet.** All styling goes in `static/css/style.css`.
- **Do not rename route functions** without updating every `url_for('...')` in `templates/` —
  the function name is the interface between `app.py` and the templates.
- **Preserve the step numbering** in placeholder routes and `database/db.py`. Don't implement a
  step's logic early or "fix" the `POST`/`GET` mismatch (see Architecture) while working on
  something else; check which step owns it first.
- **Don't introduce blueprints, an application factory, or a config object** unless a step calls
  for it — the flat single-file structure is intentional for this course.
- Pass an `error=` string to `render_template` for form failures; templates render it into
  `.auth-error` rather than raising.
