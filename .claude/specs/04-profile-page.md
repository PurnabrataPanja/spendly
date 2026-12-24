# Spec: Profile Page

## Overview

Replace the `/profile` placeholder string (`"Profile page — coming in Step 4"`) with a real page:
the first authenticated, user-scoped screen in Spendly, and the first place the app reads stored
rows and shows them back to the person they belong to. Step 3 left the session holding nothing but
`user_id`; this step is what turns that id into a page — it reads the signed-in user's own row from
`users`, renders their identity, greets them by name, and prints a read-only summary of their own
expenses.

This is principally the **design** step of the auth sequence. The page introduces a `profile-*`
component family in `static/css/style.css`, built entirely from the existing `:root` tokens and in
the visual language the landing and auth pages already established — same paper palette, same
`DM Serif Display` headings, same card and radius conventions. No new palette, no new type, no new
layout system.

It is also the first route that requires a session, so it establishes the "signed out → send them
to `/login`" behaviour that Steps 7–9 (add, edit, delete expense) will each reuse for their own
routes.

The page is **read-only**. Everything that writes — creating, editing, or deleting expenses, and
editing the profile itself — belongs to later, separately numbered steps.

## Depends on

- **Step 1 — Database Setup** (complete). Requires `get_db()` with its `row_factory` and
  `PRAGMA foreign_keys = ON`, the `users` table (`id`, `name`, `email`, `created_at`), the
  `expenses` table (`user_id`, `amount`, `date`), and the seeded `demo@spendly.com` row plus its
  eight expenses — which is what makes the summary block demonstrable without seeding anything new.
- **Step 2 — Registration** (complete). Not called by this step, but it is what guarantees every
  real row in `users` has a non-empty `name` (max 80 chars) and a lowercased `email` to display.
- **Step 3 — Login and Logout** (complete). **Hard dependency.** This step reads
  `session["user_id"]` — the single key Step 3 sets — to know whose profile to render, and it uses
  the existing `logout` endpoint for the page's sign-out affordance. Step 3 deliberately left the
  session free of cached name/email exactly so this step would read them from the database, and it
  deliberately added no route guard, noting that protecting `/profile` is this step's job.
- No dependency on Steps 5–9. Nothing here needs expense CRUD, and no expense route is touched.

## Routes

- `GET /profile` — render the signed-in user's profile page — **logged-in only**; a visitor with no
  session gets a 302 redirect to `/login`.

Served by the **existing** `profile` function in `app.py`, whose placeholder body is replaced. No
`methods=` argument is added: the page has no form, so `GET` is the only method and `POST /profile`
must keep returning 405.

The function is **not renamed**. Nothing calls `url_for('profile')` today, but this step adds the
first such reference (the navbar link), so the name becomes a fixed interface from here on.

**One existing redirect changes.** A successful `POST /login` now returns
`redirect(url_for("profile"))` instead of `redirect(url_for("landing"))` — someone who has just
signed in should land on the page that proves it, not on the marketing page with their profile a
click away. This is the only thing in Steps 2–3 that this step alters, and it **supersedes** the
redirect target recorded in `.claude/specs/03-login-and-logout.md`.

Deliberately **not** changed: the already-signed-in guard on `/login` and `/register` still returns
302 to `/`, and `/logout` still returns 302 to `/`.

Beyond that redirect there are no other route changes. In particular there is **no** `/profile/<id>`
route and no `POST /profile`: the first would invite reading someone else's data by guessing an id,
and the second is profile editing, which is not a numbered step.

## Database changes

**No database changes.** Verified against `database/db.py`: `users` already provides `id`, `name`,
`email`, and `created_at TEXT DEFAULT (datetime('now'))`, and `expenses` already provides `user_id`,
`amount`, and `date`. No new tables, columns, indexes, or constraints, and no migration.

Three new queries, all **reads**, all parameterised. They run on one connection, opened once and
closed in a `finally` block:

```
SELECT id, name, email, created_at FROM users WHERE id = ?

SELECT COUNT(*) AS count, COALESCE(SUM(amount), 0) AS total
FROM expenses WHERE user_id = ?

SELECT COUNT(*) AS count, COALESCE(SUM(amount), 0) AS total
FROM expenses
WHERE user_id = ? AND date >= ? AND date <= ?
```

- The third query's two date bounds are computed in Python — the first day of the current month and
  today, both `.isoformat()` — and passed as parameters. The `date` column holds `Y-M-D` strings, so
  string comparison is chronological.
- `COALESCE(SUM(amount), 0)` is **required**: `SUM` over zero rows returns `NULL`, not `0`, and an
  account with no expenses is the normal case for a brand-new user.
- Two small queries are used rather than one query with `CASE`-based conditional aggregation. The
  single-query version is a fine optimisation, but at this scale readability wins.
- **`password_hash` is not selected.** It is not in the column list above and must not be added
  "for completeness" — nothing on this page needs it.
- **No index is added.** `expenses.user_id` is unindexed today; adding one is the first thing to do
  at real scale, but the seeded data is eight rows and out of scope here.
- This step writes **nothing**: no `INSERT`, `UPDATE`, or `DELETE`, and therefore no `commit()`.

## Templates

- **Create:** `templates/profile.html` — extends `base.html`, overrides `title` and `content` in that
  order, and follows the page structure `login.html` and the legal pages already use (a `<section>`
  wrapping a centred container). Contents, top to bottom:

  - **Identity header** (`class="profile-header"`) — a flex row holding a **monogram avatar** and the
    name/email block. `.profile-avatar` is a circle carrying the first character of the user's name,
    uppercased, via `{{ (user["name"] or "?")[0]|upper }}` — the `or "?"` guard keeps a hypothetical
    empty name from raising `IndexError` inside the template. The avatar is **decorative and
    `aria-hidden="true"`**: it must never be the only place the name appears, so the `<h1>` beside it
    carries the real text. The block is:
    - `<h1 class="profile-title">` greeting the user by name — the page's single `h1`.
    - `<p class="profile-subtitle">` holding the email, muted.
  - **Summary card** (`class="profile-summary"`) — the money block, and the reason the page exists.
    Inside it a `.profile-stats` grid of three `.profile-stat` items, each a
    `.profile-stat-label` / `.profile-stat-value` pair: **Total spent**, **Expenses**, and
    **This month**. The labels are sentence case, the values are large and use the display font, and
    **the numeric values carry `font-variant-numeric: tabular-nums`** so the three figures align
    digit-for-digit — the one place on this page where a typographic detail genuinely earns its
    keep.
  - **Empty-state note** — when the user has no expenses at all, a muted `.profile-empty` line
    ("No expenses yet — they will show up here once you start adding them."). The stat grid **still
    renders**, showing `0` and `₹0.00`, rather than being swapped for the empty state: one layout is
    easier to keep readable in both cases, and it keeps the "this month" figure meaningful.
  - **Account card** (`class="profile-card"`) — a titled card (`.profile-card-title`, "Account")
    listing **Name**, **Email**, and **Member since** as three `.profile-row`s, each a
    `.profile-label` / `.profile-value` pair. Label left, value right; values use `--ink`, labels
    `--ink-muted`. `.profile-value` must allow long emails to wrap or truncate rather than force the
    card to overflow.
  - **Sign-out affordance** — `<a href="{{ url_for('logout') }}" class="btn-ghost">Sign out</a>`,
    reusing the existing `.btn-ghost` component that already exists at `style.css:422`. Placed in a
    `.profile-actions` block below the account card. It is a plain `GET` link, **not** a form:
    `/logout` is `GET` by Step 3's design and this step must not change it.
  - **No link to `/expenses/add`** (or to the edit/delete placeholders). Those routes still return
    `"Add expense — coming in Step 7"` and friends, so linking them would advertise a dead page.
  - **No JavaScript.** The page is static once rendered, so it defines no `scripts` block and
    `static/js/main.js` stays the empty stub it is.

- **Modify:** `templates/base.html` — the navbar's signed-in branch only. It currently renders a
  single `Sign out` link; it gains a `My profile` link to `url_for('profile')` beside it. The
  signed-out branch (`Sign in` → `url_for('login')`, `Get started` → `url_for('register')`) is
  unchanged. No new CSS class is needed: `.nav-links a` already styles any anchor inside
  `.nav-links`, so the new link and its hover are styled by rules that exist today.
  - The navbar shows the label `My profile`, **not the user's name**. Naming the user there would
    mean resolving their row on every page render — either a context processor running a query for
    `/`, `/terms`, `/privacy`, `/login`, and `/register` too, or caching the name in the session,
    which Step 3 explicitly forbade because cached values go stale. The greeting by name lives on
    `/profile`, which reads the row anyway. If the name in the navbar is wanted later, the context
    processor is the right mechanism and it deserves its own step.

## Files to change

- **`app.py`** — replace the `profile` placeholder body with the guard, the three reads, and the
  render; add `datetime` to the imports (it is not currently imported here); and change the
  successful-login redirect target from `landing` to `profile`.
- **`templates/base.html`** — add the `My profile` link to the signed-in branch of `.nav-links`.
- **`static/css/style.css`** — add a new banner-delimited `Profile page` section with the
  `profile-*` classes listed above. Place it **after the `Auth pages` section (ends line 620) and
  before the `Footer` section (starts line 622)**, so the page-level components stay together and
  the footer banner is not split from its rules. The only `:root` addition is one token:
  `--profile-width: 860px;`, sitting on the line after `--auth-width: 440px;` (line 26) which it
  parallels. Responsive tweaks go into the **existing** `@media` blocks at the bottom of the file
  (`900px` at line 752, `760px` at line 759, `600px` at line 764) — **do not add a fourth
  breakpoint block.**

## Files to create

- **`templates/profile.html`** — the only new file.

## New dependencies

**No new dependencies.** Everything needed is already installed or in the standard library:

- `session`, `redirect`, `render_template`, `url_for` from `flask` — all four are already imported
  in `app.py`.
- `get_db` from `database.db` — already imported.
- `datetime` (standard library), used only to format `created_at` and to compute this month's date
  bounds. `database/db.py` already imports it; `app.py` does not yet and gains the import.

No `flask-login`, no `Flask-WTF`, no date library (`arrow`, `pendulum`), no money or currency
package, no icon package, no new `requirements.txt` entries.

## Rules for implementation

- **No SQLAlchemy or ORMs.** Use the `sqlite3` connection returned by `get_db()`.
- **Parameterised queries only.** No f-strings, `%` formatting, or `.format()` in any SQL string.
  Every value in the three queries above is a `?` placeholder.
- **Passwords hashed with werkzeug.** This step never touches a password: it does not read
  `password_hash`, does not hash anything, and does not verify anything. Nothing password-related
  may appear on the page or in its markup — not even an inert "Change password" button.
- **Use CSS variables — never hardcode hex values.** Every colour, radius, and font in the new
  `profile-*` rules comes from the existing `:root` tokens (`--ink`, `--ink-soft`, `--ink-muted`,
  `--ink-faint`, `--paper`, `--paper-warm`, `--paper-card`, `--accent`, `--accent-light`,
  `--border`, `--border-soft`, `--radius-sm`, `--radius-md`, `--radius-lg`, `--font-display`,
  `--font-body`). The single permitted `:root` addition is `--profile-width`.
  Two traps here: parts of the landing stylesheet predate this rule and do hardcode hex values —
  **leave those alone**, do not retrofit them; and `.auth-error` at `style.css:558` is itself a
  pre-existing violator (`border: 1px solid #f5c6c2`). Neither is yours to fix, and neither is a
  licence to add more.
- **All templates extend `base.html`.** `profile.html` extends it; do not create a second layout, a
  partial, an include, or a second stylesheet.
- **Ignore the `frontend-design` skill for this step.** `.claude/skills/frontend-design/SKILL.md` is
  committed in this repo and its trigger list includes "design the X page", so it may load
  automatically on this task. Its guidance is **generic and does not describe this project** — it
  recommends a Lucide CDN script, a new `static/css/dashboard.css`, a `#F7F8FA`/`#6366F1` palette,
  and `partials/` includes, all of which violate `CLAUDE.md` (one stylesheet, no new dependencies,
  tokens not literals) and none of which match Spendly's real design language. Where it and
  `CLAUDE.md` disagree, `CLAUDE.md` and this spec win. Reusable from it in spirit only: restraint,
  consistent spacing, tabular figures for amounts.
- **Guard the route inline, and do not add a decorator.**
  `if not session.get("user_id"): return redirect(url_for("login"))` as the first statement of
  `profile()`, matching the inline-session-check style `register()` and `login()` already use.
  A reusable `login_required` decorator is the right refactor *once a second protected route
  exists* (Steps 7–9); introducing it now, for one caller, adds an abstraction the step does not
  need. **Do not** add a guard to any other route — Steps 7–9 protect their own.
- **Handle a stale session without a 500.** If the user row is gone (the database was reset or
  deleted while a cookie was still live), `fetchone()` returns `None`. In that case call
  `session.clear()` and redirect to `/login` — the same recovery as a signed-out visitor. Never
  render the page with `None` values, and never let the route raise.
- **Read identity only from the session.** The user id comes from `session.get("user_id")` and
  nothing else. Do not read an id from `request.args`, `request.form`, or the URL path, and do not
  add a `<user_id>` route converter. This is what stops the page from becoming a way to read other
  people's rows.
- **Do not cache the name or email in the session.** Step 3's rule: read them from the database on
  each request. `session["user_id"]` stays the only key this app sets.
- **Format `created_at` defensively, with no new dependency.** The column is written by SQLite's
  `datetime('now')`, i.e. UTC in the form `YYYY-MM-DD HH:MM:SS`. Parse it with
  `datetime.datetime.strptime(value, "%Y-%m-%d %H:%M:%S").strftime("%B %Y")` to display
  **"Member since December 2026"** — month and year only, which makes the UTC-versus-local difference
  immaterial. Wrap the parse in a `try`/`except (TypeError, ValueError)` that falls back to rendering
  the value as-is rather than erroring; a hand-edited or legacy row must not break the page.
- **Compute "this month" from `datetime.date.today()`** — the current calendar month, server-local,
  as `today.replace(day=1).isoformat()` and `today.isoformat()`. Do not add timezone handling, and
  note the server-local assumption in a one-line comment. No upper bound beyond today is needed for
  correctness, but pass it so the query stays explicit.
- **Expect the two summary figures to be equal with the shipped seed data.** `seed_db()` spreads its
  eight expenses between the 1st of the current month and today, so for `demo@spendly.com` all-time
  and this-month totals both read 8 expenses / ₹4,998.00. That is correct, not a copy-paste bug —
  they diverge as soon as older rows exist (`/seed-expense 1 20 6` is the way to prove it).
- **Format money in the route, not in the template.** Pass display-ready strings built with Python's
  naive-comma format (`f"{total:,.2f}"`) and keep the `₹` glyph in the template. Jinja's `|format`
  filter is printf-style and cannot produce a thousands separator, so doing it in the template would
  mean adding a custom filter — a new pattern for one page. Note the simplification: this yields
  Western grouping rather than Indian lakh grouping, which is invisible below ₹1,00,000 and is the
  honest trade for not hand-rolling a formatter.
- **`/profile` has no error channel.** There is no form on this page, so do not accept or render an
  `error=` variable, and do not use `flash()` — `base.html` renders no flash block, so flashed
  messages would be silently invisible. Its only failure modes are the two redirects.
- **Known pre-existing mobile limitation — do not "fix" it here, but know it is there.**
  `style.css:765`, inside the `@media (max-width: 600px)` block, reads
  `.nav-links a:not(.nav-cta) { display: none; }`. Since `.nav-cta` is only ever on `Get started`,
  this hides **every** navbar link for a signed-in user at ≤600px — `Sign out` is already invisible
  there today, and `My profile` will be too. This step neither introduces nor worsens that, and
  changing it means redesigning the mobile navbar (a hamburger, or a signed-in CTA), which is not
  this step. **Do not add `nav-cta` to the new link to work around it** — that would repurpose the
  class's meaning. Note it in the PR body as a follow-up.
- **Scope discipline (per `CLAUDE.md`).** While working on this step, do **not** touch:
  `/register` and `/login` (Steps 2–3, working) — **with the one exception of the successful-login
  redirect target** described under Routes, which this step deliberately changes from `landing` to
  `profile`. Nothing else about either route changes: their validation, error messages, guards, and
  `methods=` lists stay exactly as Steps 2–3 left them. Also do not touch `/logout` (Step 3 — it
  keeps `GET` and its `session.clear()` body); `/expenses/add` (Step 7); `/expenses/<int:id>/edit`
  (Step 8); `/expenses/<int:id>/delete` (Step 9). Those four placeholder routes must still return
  their `"… — coming in Step N"` strings after this change. Do not implement expense CRUD, a
  category breakdown, a chart, an avatar upload, a profile-edit form, or a "change password" form;
  do not add a `POST /profile`.
- **The page is read-only and must not re-render a placeholder.** After this step `/profile` returns
  a real page; the string `"Profile page — coming in Step 4"` must be gone from `app.py`.
- **Keep the `app.py` style:** 4-space indent, **double-quoted strings only**, `snake_case` function
  names, the 66-dash banner comments, one connection per request closed in a `finally` block, and no
  `commit()` because nothing is written.
- **CSS house style:** kebab-case, `profile-` prefixed, a new banner-delimited section rather than
  scattered rules, tokens instead of literals, and no inline `style=` attributes anywhere. Do not
  add a second stylesheet. Match the existing section banners exactly — 70 dashes, `/* … */`, the
  section name padded with spaces.

## Definition of done

- [ ] `python app.py` starts on port 5001 with no errors, and `GET http://localhost:5001/profile`
      **with no cookie** returns a **302 whose `Location` is `/login`** — not the placeholder string
      and not a 500.
- [ ] Following that redirect, `/login` returns 200 and renders the sign-in form normally.
- [ ] Signing in as `demo@spendly.com` / `demo123` returns a **302 whose `Location` is `/profile`**
      — not `/`. Following it lands on the profile page (200), with the navbar showing `My profile`
      and `Sign out`.
- [ ] A freshly **registered** account still 302s to `/login`, and signing in from there 302s to
      `/profile`, so the Step 2 → Step 3 → Step 4 chain holds end to end.
- [ ] The already-signed-in guard is **unchanged**: while signed in, `GET /login` and `GET /register`
      still return **302 to `/`**, not to `/profile`, and `/logout` still returns 302 to `/`.
- [ ] Signing in as `demo@spendly.com` / `demo123` then requesting `GET /profile` returns **200**,
      and the page shows the text **`Demo User`** and **`demo@spendly.com`**.
- [ ] The page renders exactly **one `<h1>`**, and it is the greeting — the monogram avatar is
      marked `aria-hidden="true"` and is not the only place the name appears.
- [ ] **Member since** renders as a month and year in the form `December 2026`, not a raw
      `2026-12-24 18:54:55` timestamp.
- [ ] The navbar on `/profile` shows **`My profile`** and **`Sign out`**; the navbar on `/` while
      signed out shows **`Sign in`** and **`Get started`** and no `My profile` link.
- [ ] Clicking `My profile` from the landing page navigates to `/profile` (302 → 200 chain), and
      `Sign out` from `/profile` returns 302 to `/` with the navbar back to signed-out links.
- [ ] The summary shows **8 expenses** and a total of **₹4,998.00**, matching
      `SELECT COUNT(*), SUM(amount) FROM expenses WHERE user_id = 1` → `8` and `4998.0` (the seeded
      demo user's rows).
- [ ] With the seed data, the "this month" figure also reads **₹4,998.00** — expected, since every
      seeded date falls in the current month.
- [ ] Running `/seed-expense 1 20 6` and reloading `/profile` makes the all-time and this-month
      figures **differ**, proving the two queries are genuinely bounded differently rather than one
      value printed twice.
- [ ] A **brand-new account** (registered through `/register`, which creates no expenses) shows
      `0` expenses and `₹0.00`, renders the empty-state note, and produces no error — confirming
      `COALESCE` handles `SUM` over zero rows.
- [ ] A **stale session** — sign in as a throwaway user, then
      `DELETE FROM users WHERE email = '<that user>'` directly in SQLite — returns a **302 to
      `/login`** on the next `GET /profile`, with no traceback, and the navbar shows signed-out
      links afterwards (the session was cleared).
- [ ] **No other user's data is reachable through this page**: `app.py`'s `profile()` reads an id
      from `session` only — inspecting it finds no `request.args`, no `request.form`, and no
      `<int:id>` in the profile route, and `/profile/<anything>` 404s.
- [ ] **No password material is rendered:** viewing the source of `/profile` finds no `scrypt:`,
      `pbkdf2:`, or `password_hash` substring.
- [ ] **The page is read-only:** loading `/profile` five times leaves the `users` and `expenses` row
      counts unchanged (no `INSERT`/`UPDATE`/`DELETE`, no `commit()` in the route).
- [ ] `POST /profile` still returns **405** — no form was added.
- [ ] The other placeholders are intact: `/expenses/add`, `/expenses/<id>/edit`, and
      `/expenses/<id>/delete` still return their `"… — coming in Step N"` strings, and
      `"Profile page — coming in Step 4"` appears nowhere in `app.py`.
- [ ] Steps 2–3 still behave: `/register` rejects a duplicate email with `.auth-error`; `/login`
      rejects a wrong password with the generic message; `GET /logout` returns 302; while signed in,
      `/login` and `/register` still 302 to `/`.
- [ ] `/`, `/terms`, and `/privacy` still return 200.
- [ ] **Tokens only:** the new `profile-*` section in `static/css/style.css` contains no hex colour
      literal (searching that section for `#` finds only the banner comments), and the only `:root`
      change is the added `--profile-width` token.
- [ ] **One stylesheet:** `static/css/style.css` is the only CSS file, and `profile.html` contains
      no inline `style=` attribute and no `<style>` block.
- [ ] **No new JS:** `profile.html` defines no `scripts` block, `static/js/main.js` is unchanged, and
      no `<script>` tag — Lucide or otherwise — was added to `base.html`.
- [ ] **Responsive:** at a 900px-wide viewport the three stat items still sit on one row; at 760px
      they stack to a single column and the cards keep their padding; at 600px the page produces no
      horizontal scrolling and no element overflows its card. The page adds **no new `@media`
      block** — the tweaks live in the existing `900px`/`760px`/`600px` blocks.
- [ ] **Mobile navbar (expected, pre-existing):** at a 600px viewport while signed in, the navbar
      shows no links — `.nav-links a:not(.nav-cta)` hides them. Confirm the page itself still
      renders and is usable, and confirm the change did not alter this behaviour either way.
- [ ] `pytest` runs clean (there are still no test files; this is a smoke check that nothing broke
      at import time).
