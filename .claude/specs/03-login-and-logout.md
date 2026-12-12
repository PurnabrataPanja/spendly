# Spec: Login and Logout

## Overview

Turn the GET-only `/login` stub into a working sign-in flow, and replace the `/logout` placeholder
string with a real sign-out. Login validates the submitted email and password against the `users`
table, verifies the password with werkzeug's `check_password_hash`, and starts a session holding the
user's id. Logout clears that session. Both are Step 3 of the Spendly roadmap: Step 2 created user
rows but deliberately started no session, so a freshly registered account had no way to actually
sign in — this step closes that loop. It is also the prerequisite for every logged-in feature that
follows (`/profile` in Step 4, and all expense CRUD after it), because those need a way to know
*which* user is making the request.

This step also introduces the application's first piece of authentication state, and with it the
first use of Flask's `session` object — which requires a `secret_key` that does not exist anywhere
in the project yet. Adding it is part of this step, and it is the one change here that is not
optional.

## Depends on

- **Step 1 — Database Setup** (complete). Requires `get_db()` and the `users` table, whose
  `email UNIQUE NOT NULL` and `password_hash NOT NULL` columns this step reads.
- **Step 2 — Registration** (complete). Login is the counterpart to registration and depends on its
  decisions: registration stores emails **lowercased** and hashes with `generate_password_hash`, so
  login must normalise the submitted email identically and must verify with
  `check_password_hash`. Without that parity, no stored row would ever match and login could not
  succeed for any account created in Step 2. Step 2's success redirect to `/login` also only
  becomes useful here.
- No dependency on Step 4 (`/profile`) or later steps.

## Routes

- `GET /login` — render the sign-in form — public
- `POST /login` — verify credentials, start the session, redirect — public
- `GET /logout` — clear the session, redirect — public

`login` and `logout` are the **existing** functions in `app.py`. Both keep their current names:
`url_for('login')` is already referenced from `templates/base.html` and `templates/register.html`,
and this step adds the first `url_for('logout')` reference, so both names are fixed interfaces.

No new route function is introduced, and no `methods=` change is needed on `/logout` — it keeps its
current default of `GET`.

## Database changes

**No database changes.** Verified against `database/db.py`: the `users` table already provides
everything this step needs — `id`, `name`, `email` (UNIQUE), and `password_hash`. No new tables,
columns, indexes, or constraints are required, and no migration is needed.

Exactly one new query is introduced, a parameterised read:

```
SELECT id, name, password_hash FROM users WHERE email = ?
```

Nothing is written. Login never modifies the `users` table, so `created_at` and every other column
are untouched by this step.

## Templates

- **Create:** None.
- **Modify:** `templates/base.html` — the navbar needs to reflect the session so that signing in and
  out is visible and so that `/logout` is reachable from the UI. Both cases already exist in the
  markup today, so this is a conditional around the current two links:

  - When `session.get("user_id")` is set: render a single `Sign out` link to `url_for('logout')`.
    The existing `Get started` call-to-action and the `Sign in` link are not rendered.
  - Otherwise: render exactly the current two links, `Sign in` → `url_for('login')` and
    `Get started` → `url_for('register')`, unchanged.

  No new CSS is needed and none may be added: `.nav-links a` already styles any anchor inside
  `.nav-links`, so the `Sign out` link — and its hover — is styled by rules that exist today.

  Deliberately **not** included here: greeting the user by name, or user-specific avatar/menu
  chrome. That is profile work; Step 4 owns it. The navbar change is limited to the auth
  affordance, and this keeps the step to two lines of Jinja with zero new markup patterns.

## Files to change

- **`app.py`** — add the `secret_key`, add the `POST` method to the existing `login` route and
  implement its handler, and replace the body of the `logout` route.
- **`templates/base.html`** — the conditional navbar described above.

## Files to create

**None.**

## New dependencies

**No new dependencies.** Everything needed is already installed or in the standard library:

- `session` from `flask` (3.1.3, already a dependency).
- `check_password_hash` from `werkzeug.security` (3.1.6 — the same module
  `generate_password_hash` already comes from in `app.py` and `database/db.py`).
- `os` (standard library), only for reading `SECRET_KEY` from the environment.

No `flask-login`, no `Flask-WTF`, no session-store package, and no new `requirements.txt` entries.
Cookies are Flask's own signed client-side session; no server-side session store is added.

## Rules for implementation

- **No SQLAlchemy or ORMs.** Use the `sqlite3` connection returned by `get_db()`.
- **Parameterised queries only.** No f-strings, `%` formatting, or `.format()` in any SQL string.
- **Passwords hashed with werkzeug.** Verify with `check_password_hash(row["password_hash"],
  password)`. Never compare a plaintext password to the stored hash with `==`. The plaintext
  password must never be stored, logged, or printed — and this includes not putting it in an error
  message or a debug print.
- **Use CSS variables — never hardcode hex values.** This step adds **no CSS at all**. Any new
  colour, size, or radius must come from the existing `:root` tokens, and in practice nothing new
  is needed.
- **All templates extend `base.html`.** Do not create a second layout, a partial, or a second
  stylesheet.
- **Set `app.secret_key` (required, not optional).** Flask raises
  `RuntimeError: The session is unavailable because no secret key was set.` on the first
  `session[...]` assignment, so without this login fails outright. Read it from the environment with
  a development fallback:
  `app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")`.
  The fallback exists so the course project runs with no setup; it is a **development-only**
  placeholder and must be documented as such in a comment. Real deployments must set `SECRET_KEY`.
  `.env` is already gitignored, so a real key belongs there, never in `app.py`. Do not commit a
  real secret value.
- **Do not introduce a config object, an application factory, or blueprints** (`CLAUDE.md`). A
  single `app.secret_key = ...` assignment near the `Flask(__name__)` line is the intended shape.
- **Normalise the email on login exactly as Step 2 does on registration: `.strip().lower()`.**
  Regression risk worth stating plainly: registration lowercased emails before inserting, so a
  login that does not lowercase will fail to match any account created through `/register` or the
  seeded `demo@spendly.com` row. The two normalisations must stay identical.
- **Do not strip the password.** Whitespace is part of a password; stripping it would make stored
  hashes unreachable. (Registration does not strip it either.)
- **Do not re-apply the 8-character minimum at login.** That rule belongs to registration. At
  sign-in, length is irrelevant — the hash either verifies or it does not — and a length check would
  both leak information about which inputs are "interesting" and reject valid legacy accounts.
- **Use one generic failure message for bad credentials.**
  `"Invalid email or password."` is returned for an unknown email **and** for a wrong password, and
  the two paths must be indistinguishable in status, wording, and timing of the response. Do not
  report "no account with that email" — that would turn the form into an account-enumeration
  oracle. Missing-field handling is below and is the only case with a different message, because it
  reveals nothing.
- **Validation order on `POST /login`**, first failure wins, each returning
  `render_template("login.html", error=...)` with HTTP 200:
  1. `email` or `password` empty after `request.form.get(field, "")` → `"Please enter your email
     and password."` (no database hit).
  2. Look up the row; if `fetchone()` returns `None` → the generic message.
  3. Verify the hash; if it fails → the generic message.
  Only when all three pass does the session start.
- **Do not leak whether an email exists**, and **do not** add a dummy-hash timing-equalisation step
  to defend against response-timing analysis. That is a real technique but out of scope for a
  course step; note it rather than implementing it.
- **Session contents: `session["user_id"]` only.** Do not cache the name or email in the session —
  cached values go stale if the row changes, and Step 4 can read what it needs from the database.
  Set it only after the password has verified.
- **Logout must call `session.clear()`**, not just `session.pop("user_id")`, so that any future
  session keys are dropped too.
- **Documented trade-off — logout is a `GET`.** The route is `GET` per the existing placeholder and
  the navbar needs a plain link. A `GET` logout can in principle be triggered cross-site by an
  `<img>` tag. This is accepted for now because the project has no CSRF protection anywhere (no
  `Flask-WTF`) and the worst case is a nuisance sign-out, not data loss or privilege gain. Making it
  `POST`-only with a form and a CSRF token is a later hardening step; do not do it here.
- **Redirect targets.** On successful login, `redirect(url_for("landing"))` (302) — the landing page
  is a complete, already-styled page, and the changed navbar is the visible proof that the session
  started. On logout, `redirect(url_for("landing"))` as well, so signing out lands somewhere public
  regardless of which page the link was clicked from.
- Report failures by passing an `error=` string to `render_template("login.html", error=...)` so the
  existing `{% if error %}` block renders it into `.auth-error`. Do **not** use `flash()`:
  `base.html` renders no flash block, so flashed messages would be silently invisible. Logout has no
  message to show at all and needs none.
- **Scope discipline (per `CLAUDE.md`).** While working on this step, do **not** touch:
  `/register` (Step 2, working); `/profile` (Step 4 — it must keep returning
  `"Profile page — coming in Step 4"`); `/expenses/add` (Step 7); `/expenses/<id>/edit` (Step 8);
  `/expenses/<id>/delete` (Step 9).
- **Do not add a `login_required` decorator or any route guard.** Protecting `/profile` and the
  expense routes is the concern of the steps that build them. Adding a guard now would either do
  nothing (no route needs it yet) or pre-empt a later step's design. Explicitly out of scope.
- **Redirect an already-signed-in user away from `/login` and `/register`.** Both routes return
  `redirect(url_for("landing"))` (302) as their first statement when `session.get("user_id")` is
  set — before the `POST` branch, so a signed-in visitor can neither re-authenticate nor create a
  second account through either form. This must not break the `/register` → `/login` flow:
  registration starts no session, so a newly registered user is still correctly shown the sign-in
  form.
- Keep the existing `app.py` style: 4-space indent, **double-quoted strings only**, `snake_case`
  function names, and the 66-dash banner comments. Use one connection per request, closed in a
  `finally` block. Login performs no `commit()` because it performs no write.

## Definition of done

- [ ] `python app.py` starts on port 5001 with no `RuntimeError` about a missing secret key, and
      `GET http://localhost:5001/login` returns 200 with the form unchanged and no error block
      present.
- [ ] Posting the seeded credentials — `demo@spendly.com` with `demo123` — returns a **302**, sets a
      session cookie, and redirects to `/`.
- [ ] Following that redirect, the navbar shows **`Sign out`** and no longer shows `Sign in` or
      `Get started`.
- [ ] `GET /login` while not signed in still shows `Sign in` and `Get started` — the navbar
      conditionals work in both directions.
- [ ] The same email in different case (`Demo@Spendly.com`) also signs in successfully, proving
      login normalises identically to registration.
- [ ] A wrong password for a real account re-renders `/login` (HTTP 200) with a visible message
      inside `.auth-error`, and **no session cookie is issued** (no `Set-Cookie` carrying a session
      on that response).
- [ ] An email that does not exist at all produces an error message **identical** to the wrong-
      password case, and likewise sets no session cookie.
- [ ] A short-but-real password — e.g. `demo12` (6 characters) for `demo@spendly.com` — is rejected
      with the generic credentials message, **not** with a length error, proving login does not
      re-apply registration's 8-character rule.
- [ ] An empty email and an empty password each re-render the form with an error and set no session
      cookie.
- [ ] While **signed in**, `GET /login` and `GET /register` each return **302 to `/`** instead of a
      form, and `POST /login` and `POST /register` with otherwise-valid bodies also return 302 —
      without changing the session or adding a row to `users`.
- [ ] While **signed out**, `GET /login` and `GET /register` still render their forms with 200, so
      the guard is conditional on the session rather than an unconditional redirect.
- [ ] Immediately after a successful `/register` (which starts no session), `GET /login` still
      renders the sign-in form with 200 — the Step 2 redirect flow is intact.
- [ ] Right after a successful login, `GET /logout` returns a **302** to `/`; following it, the
      navbar shows `Sign in` and `Get started` again, and re-requesting a page with the same cookie
      confirms the session is gone.
- [ ] `GET /logout` while not signed in returns **302** rather than erroring — clearing an empty
      session is harmless.
- [ ] Reusing a signed-in cookie to load `/` then `/logout` then `/` again shows the authenticated
      state appearing and then disappearing, end to end.
- [ ] `/register` still works exactly as in Step 2: a fresh signup returns 302 to `/login`, and a
      duplicate email still re-renders with `.auth-error`.
- [ ] `/profile` still returns `"Profile page — coming in Step 4"`, and `/expenses/add`,
      `/expenses/<id>/edit`, `/expenses/<id>/delete` still return their "coming in Step N" strings.
- [ ] `/`, `/terms`, and `/privacy` still return 200.
- [ ] `users` row count is **unchanged** by logging in and out — this step writes nothing to the
      database.
- [ ] No plaintext password appears in the database file, in the terminal output of the dev server,
      or anywhere in `app.py`.
- [ ] The single new SQL statement is parameterised — inspecting `app.py` finds exactly one new
      query and no f-string, `%`, or `.format()` inside it.
- [ ] No new stylesheet, no new CSS file, and no inline `style=` attributes were added; the only
      template change is the navbar conditional in `base.html`.
- [ ] `pytest` runs clean (there are still no test files; this is a smoke check that nothing broke
      at import time).
