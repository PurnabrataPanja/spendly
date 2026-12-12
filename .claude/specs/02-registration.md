# Spec: Registration

## Overview

Turn the existing GET-only `/register` stub into a working sign-up flow: validate the submitted
name, email, and password; hash the password with werkzeug; insert the new row into the `users`
table through `get_db()`; and redirect to `/login`. This is Step 2 of the Spendly roadmap — the
first auth step, built directly on the database layer from Step 1. It exists to close the known gap
documented in `CLAUDE.md` where `register.html` posts to a route that does not accept `POST` and so
returns 405. Every later user-scoped feature (login, logout, profile, expense CRUD) needs real user
rows to exist, and this step is what creates them.

## Depends on

- **Step 1 — Database Setup** (complete). This step requires the `users` table to exist with its
  `email UNIQUE NOT NULL` constraint, and requires `get_db()` from `database/db.py` to return a
  connection with `row_factory` set and `PRAGMA foreign_keys = ON`.
- No dependency on any other step. Login, logout, and profile are explicitly **out of scope**.

## Routes

- `GET /register` — render the sign-up form — public
- `POST /register` — validate the submission, create the user, redirect to `/login` — public

Both are served by the **existing** `register` function, by adding `methods=["GET", "POST"]` to its
current `@app.route("/register")` decorator. No new route function is introduced, and the function
is **not renamed** — `url_for('register')` is referenced from `templates/base.html` and
`templates/login.html`, so the endpoint name is a fixed interface.

## Database changes

**No database changes.** Verified against `database/db.py`: the `users` table already provides
everything this step needs — `id INTEGER PRIMARY KEY AUTOINCREMENT`, `name TEXT NOT NULL`,
`email TEXT UNIQUE NOT NULL`, `password_hash TEXT NOT NULL`, and
`created_at TEXT DEFAULT (datetime('now'))`. No new tables, columns, or constraints are required.
`created_at` is left to its column default rather than being passed explicitly.

## Templates

- **Create:** None.
- **Modify:** None required. `templates/register.html` is already complete for this feature: it
  posts `name`, `email`, and `password` to `/register`, and it already renders an `error` variable
  into `.auth-error` (`{% if error %}`), which is the failure channel this step uses. The form
  markup, field names, and `required` flags must stay as they are — the route is written to match
  the existing template, not the other way around.

  One pre-existing deviation, **optional and not required for this step**: the form hardcodes
  `action="/register"` instead of using `url_for('register')` as the project convention prefers.
  Only touch this if the rest of the work is done and verified.

## Files to change

- `app.py` — add the `POST` method to the existing `register` route and implement its handler.
  This means importing `request`, `redirect`, `url_for` from `flask`, and `generate_password_hash`
  from `werkzeug.security`, plus `sqlite3` for the integrity-error case.

## Files to create

**None.**

## New dependencies

**No new dependencies.** Everything needed is already installed or in the standard library:
`flask` 3.1.3 (`request`, `redirect`, `url_for`), `werkzeug` 3.1.6
(`generate_password_hash` — already used by `database/db.py`), and `sqlite3` (standard library).
No `Flask-WTF`, no `flask-login`, no form-validation package, and no new `requirements.txt` entries.

## Rules for implementation

- **No SQLAlchemy or ORMs.** Use the `sqlite3` connection returned by `get_db()`.
- **Parameterised queries only.** No f-strings, `%` formatting, or `.format()` in any SQL string.
- **Passwords hashed with werkzeug** — `generate_password_hash` from `werkzeug.security`. The
  plaintext password must never be stored, logged, or printed.
- **Use CSS variables — never hardcode hex values.** This step should not need any new CSS at all;
  the `.auth-error` styling already exists in `static/css/style.css`.
- **All templates extend `base.html`.** `register.html` already does; do not create a second layout.
- Add `methods=["GET", "POST"]` to the existing decorator; **do not rename** the `register`
  function, since `url_for('register')` is used in conditional templates.
- **Scope discipline (per `CLAUDE.md`):** do not implement or "fix" `/login`, `/logout`, or
  `/profile` while working on this step. `/login` staying GET-only is expected — registration is
  allowed to redirect to a page whose own POST handling belongs to a later step.
- Report failures by passing an `error=` string to `render_template("register.html", error=...)`.
  Do **not** use `flash()`: `base.html` renders no flash-message block, so flashed messages would
  be silently invisible.
- **Do not repopulate the form fields on error.** `register.html` has no `value=` attributes, and
  keeping the template untouched is a deliberate trade: a failed submit costs one retype in exchange
  for zero template churn.
- Validation rules, all enforced server-side before any insert:
  - `name` — required, non-empty after `.strip()`; max 80 characters.
  - `email` — required; must contain `@` with text either side, and a `.` in the domain; max 254.
    **Normalise with `.strip().lower()` before use**, because SQLite's `UNIQUE` is case-sensitive
    and would otherwise allow both `Foo@x.com` and `foo@x.com` as separate accounts.
  - `password` — required, at least 8 characters (matching the template's
    "Min. 8 characters" placeholder copy).
- Duplicate-email handling must rely on the **`UNIQUE` constraint as the authority**, not on a
  pre-flight `SELECT`: attempt the insert and catch `sqlite3.IntegrityError`, turning it into the
  friendly `"An account with that email already exists."` error. A `SELECT`-then-`INSERT` sequence
  is a race and must not be the only guard.
- Use one connection per request, closed in a `finally` block; `commit()` on success.
- Keep the existing `app.py` style: 4-space indent, **double-quoted strings only**, `snake_case`
  function names, and the 66-dash banner comments for any new section.
- Registration does **not** start a session. After a successful insert, redirect with
  `redirect(url_for("login"))`, which returns 302. Session handling is a later step's job.

## Definition of done

- [ ] `python app.py`, then `GET http://localhost:5001/register` returns 200 and renders the
      existing form unchanged.
- [ ] Submitting the form with a fresh name, a fresh email, and an 8+ character password returns
      a **302 redirect to `/login`** — the 405 is gone.
- [ ] That submission creates exactly one new row in `users`, with the submitted name and the
      normalised (lowercased) email.
- [ ] The stored `password_hash` is a werkzeug hash (begins with `scrypt:` or `pbkdf2:`), is not
      the plaintext password, and `check_password_hash(row["password_hash"], "<password>")`
      returns `True`. The plaintext password appears nowhere in the database file or console.
- [ ] Submitting the **same email again** re-renders `/register` (HTTP 200) with a visible message
      inside `.auth-error`, and the `users` row count is **unchanged**.
- [ ] Submitting an email that differs from an existing one **only by case** (e.g.
      `Demo@Spendly.com` against the seeded `demo@spendly.com`) is rejected the same way.
- [ ] A password of 7 characters re-renders the form with an error and inserts no row; 8 characters
      is accepted.
- [ ] An empty/whitespace-only name, an email with no `@`, and an email whose domain has no `.`
      each re-render the form with an error and insert no row.
- [ ] A direct `GET /register` still renders the form with no error block present.
- [ ] `/login`, `/logout`, and `/profile` behave exactly as before this change (`/login` still
      `GET`-only; the two placeholders still return their "coming in Step N" strings).
- [ ] Every SQL statement in the new code is parameterised — inspecting `app.py` finds no
      f-string, `%`, or `.format()` inside a query.
- [ ] No new stylesheet, no new CSS file, and no inline `style=` attributes were added.
