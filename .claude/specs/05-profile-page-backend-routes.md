# Spec: Profile Page Backend Routes

## Overview

Step 4 built `/profile` as a **read-only** page: it reads the signed-in user's row, renders their
identity, and prints a summary of their expenses. Its spec closed with an explicit promise — "it
does not read `password_hash`, does not hash anything, and does not verify anything. Nothing
password-related may appear on the page" — and pushed everything that writes to later steps.

This step cashes that promise in. It adds the two write routes the profile page needs to stop being
a dead end: **editing your own name and email**, and **changing your own password**. Both are
self-service and self-scoped — a signed-in user may only ever act on their own row, and the id comes
from `session["user_id"]` and nowhere else.

It is also the first step in Spendly that **mutates the `users` table after account creation**. Steps
2 and 3 only ever `INSERT`ed a row or read one back; nothing has run an `UPDATE` against `users`
until now. That makes this step the first place the app has to reason about the `UNIQUE` constraint
on `users.email` on a code path other than registration, and the first place a password is verified
against a stored hash outside of `login()`.

Scope is deliberately narrow. This is **not** expense CRUD (Steps 7–9), not a delete-account
feature, not an avatar upload, and not a "resend verification email" flow. It is two forms and two
handlers.

## Depends on

- **Step 1 — Database Setup** (complete). Needs the `users` table as it already stands: `name`,
  `email UNIQUE NOT NULL`, and `password_hash`. No schema change is required, and none is made.
- **Step 2 — Registration** (complete). **Hard dependency for behaviour, not just for data.** This
  step's email validation is a deliberate copy of `register()`'s checks, and the
  `sqlite3.IntegrityError`-catches-the-duplicate idiom is lifted straight from it. Registration is
  also what established that emails are stored **lowercased** — a rule this step must preserve or it
  will silently create a second account-matching problem for its own `login()`.
- **Step 3 — Login and Logout** (complete). **Hard dependency.** Supplies `session["user_id"]`, the
  only key the app sets, and `generate_password_hash` / `check_password_hash` are already imported
  in `app.py` from this step. Its rule that the session holds **no** cached name, email, or password
  state is what makes this step re-read the row on every POST.
- **Step 4 — Profile Page** (complete, merged as PR #5). **Hard dependency.** This step edits
  `templates/profile.html`, the `profile()` view, and the `Profile page` section of
  `static/css/style.css` — all created by Step 4. It also adopts the two conventions Step 4
  established: the inline session guard, and rendering display-ready money strings from the route.
- No dependency on Steps 6–9.

## Routes

Two new routes, both **POST-only**, both **logged-in only**:

- `POST /profile/edit` — update the signed-in user's `name` and `email` — **logged-in only**;
  a visitor with no session gets a 302 redirect to `/login`, and any other method gets 405.
- `POST /profile/password` — change the signed-in user's password — **logged-in only**, same two
  failure modes.

Both are new `snake_case` functions, `edit_profile` and `change_password`, placed in `app.py`
immediately after `profile()` (which ends at line 197), before the `add_expense` placeholder at
line 200.

**Why two new paths rather than `POST /profile`.** Step 4's spec pinned the existing route's method
set: "No `methods=` argument is added: the page has no form, so `GET` is the only method and
`POST /profile` must keep returning 405." Teaching `/profile` to accept POST would quietly break a
documented, testable property of the previous step. Two form-shaped paths also keep each handler's
validation self-contained instead of branching on a hidden `action` field.

**Neither route is added to the navbar and neither is linked from anywhere but `/profile`.** They
are form `action` targets, not navigable pages.

**No existing route changes.** In particular:

- `profile()`'s **guard behaviour is unchanged** — same redirect to `/login` for a visitor, same
  `session.clear()` + redirect when the row is missing.
- `profile()` stays **`GET`-only**, so `POST /profile` still returns 405.
- `/login`, `/register`, and `/logout` are **not touched**. Their validation, error messages,
  guards, and method lists stay exactly as Steps 2–3 left them.
- `/expenses/add`, `/expenses/<int:id>/edit`, and `/expenses/<int:id>/delete` still return their
  `"… — coming in Step N"` strings.

**One deliberate refactor, called out for review.** Step 4's spec deferred a shared guard with a
specific trigger: "A reusable `login_required` decorator is the right refactor *once a second
protected route exists* (Steps 7–9); introducing it now, for one caller, adds an abstraction the
step does not need." This step takes that up. It adds one module-level decorator above the Routes
banner:

```python
def login_required(view):
    """Send signed-out visitors to the login page. Wraps `view` unchanged."""
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped
```

...decorates all three protected views with it, and deletes the inline guard comment and `if` block
from `profile()`. The behaviour is **byte-for-byte identical** — same status code, same `Location`
— which is what makes it safe to fold into a feature step rather than its own. `functools.wraps` is
required: without it, Flask would register all three endpoints under the name `wrapped` and
`url_for('profile')` — called by `base.html:23` and by `login()`'s redirect — would raise.

If you would rather keep this step's diff strictly additive, the alternative is three copies of the
same three-line guard. Say so at review and the decorator can be dropped without touching anything
else in this spec.

## Database changes

**No database changes.** Verified against `database/db.py:12-31`: `users` already provides every
column this step writes — `name TEXT NOT NULL`, `email TEXT UNIQUE NOT NULL`, and
`password_hash TEXT NOT NULL`. No new tables, columns, indexes, or constraints, and no migration.

Two writes, both **updates to exactly one row**, both parameterised, both followed by `commit()`:

```
UPDATE users SET name = ?, email = ? WHERE id = ?

UPDATE users SET password_hash = ? WHERE id = ?
```

Notes on the writes:

- **The `WHERE id = ?` is the security boundary.** The id is `session["user_id"]`, never a form
  field, never `request.args`, never a URL segment. Neither statement has a path that can reach a
  row the visitor does not own.
- **The `UNIQUE` constraint on `email` is the real authority on duplicates**, exactly as
  `register()` reasoned. A `SELECT`-then-`UPDATE` check would race; catching
  `sqlite3.IntegrityError` cannot. This is why the email path needs a `try`/`except` rather than a
  pre-flight check.
- **No `updated_at` column is added.** It is the obvious next thing, but it is a schema change to a
  course project mid-sequence for a feature nobody asked to audit, and Step 4 already declined the
  same temptation.
- **The password update stores a fresh hash, never the plaintext**, via
  `generate_password_hash(password)`. The plaintext exists only as a local variable inside the
  request.
- **Nothing else is written.** No `INSERT`, no `DELETE`, and — importantly — **no write to any
  `expenses` row**. The three summary reads from Step 4 are unchanged.

## Templates

- **Create:** No new templates.

- **Modify:** `templates/profile.html` — add a notice banner and two new cards to the existing
  `.profile-container`, reusing the classes Step 4 already defined. Nothing above
  `.profile-actions` (line 62) is removed or reordered.

  - **Notice banner** — immediately inside `.profile-container`, above `.profile-header`:
    `{% if notice %}<div class="profile-notice">{{ notice }}</div>{% endif %}`. Rendered only on
    the redirect back from a successful POST.

  - **Edit profile card** — a `.profile-card` placed after the existing Account card, titled
    `Edit profile` via `.profile-card-title`. Contains a `method="POST" action="/profile/edit"`
    form with:
    - An `error` block, `{% if error and error_form == "profile" %}`, rendering into
      `.auth-error` — the same component `login.html:17` and `register.html:17` already use.
    - `type="text" id="name" name="name" class="form-input" required` — prefilled with
      `value="{{ form_name }}"`.
    - `type="email" id="email" name="email" class="form-input" required` — prefilled with
      `value="{{ form_email }}"`.
    - `<button type="submit" class="btn-submit">Save changes</button>`.

  - **Change password card** — a second `.profile-card`, titled `Change password`. Contains a
    `method="POST" action="/profile/password"` form with:
    - An `error` block, `{% if error and error_form == "password" %}`.
    - `type="password" id="current_password" name="current_password" class="form-input" required`
      — the proof of identity, and the reason this route cannot be a bare `UPDATE`.
    - `type="password" id="new_password" name="new_password" class="form-input" required` — the
      new password.
    - `type="password" id="confirm_password" name="confirm_password" class="form-input" required`
      — a confirmation field. Registration has none, but a mistyped password change locks the user
      out of their own account, so the field earns its place here.
    - `<button type="submit" class="btn-submit">Update password</button>`.
    - **No `value=` attribute on any of the three password inputs**, ever — a browser must never be
      handed a password back, and a failed attempt must come back empty.

  - Attribute order on every new input follows the house rule: `type`, `id`, `name`, `class`,
    `placeholder`, then boolean flags (`required`). Ids are prefixed per form
    (`current_password`, not `password`) so the two cards cannot collide.

  - **No JavaScript.** Both forms are plain HTML POSTs; `profile.html` still defines no `scripts`
    block, and `static/js/main.js` stays the empty stub it is.

- **Not modified:** `templates/base.html`. The navbar already links to `url_for('profile')` from
  line 23, which is still the right destination — this step adds no new page. `base.html` renders
  **no flash block**, so `flash()` remains unusable; that is why the success path uses a
  query-string notice instead (see Rules).

## Files to change

- **`app.py`** — add `import functools` to the imports; add the `login_required` decorator above the
  Routes banner; apply it to `profile()` and delete its now-redundant inline guard; extract the
  profile page's template context into a module-level helper; and add the `edit_profile` and
  `change_password` views after `profile()`.
- **`templates/profile.html`** — add the notice banner and the two form cards described above.
- **`static/css/style.css`** — add `.profile-notice` (and any form-layout rules the two cards
  genuinely need) to the **existing** `Profile page` section, which spans lines 623–756. Responsive
  tweaks, if any, go into the **existing** `@media` blocks at lines 887 (`900px`), 894 (`760px`),
  and 901 (`600px`) — **do not add a fourth breakpoint block.**

## Files to create

**No new files.** This step adds no template, no stylesheet, no script, and no test file.

## New dependencies

**No new dependencies.** Everything needed is already installed or in the standard library:

- `functools` (standard library) — `wraps`, for the decorator. Newly imported in `app.py`.
- `sqlite3` — already imported at `app.py:3`, for the `IntegrityError` catch.
- `generate_password_hash` / `check_password_hash` — already imported at `app.py:6` from Step 3.
- `session`, `redirect`, `render_template`, `request`, `url_for` — all already imported at
  `app.py:5`.
- `get_db` — already imported at `app.py:8`.

No `Flask-WTF`, no `flask-login`, no email-validation package, no password-strength package, no new
`requirements.txt` entries.

**Note the CSRF gap.** This app has no CSRF protection on any form — Steps 2 and 3 shipped without
it, and `Flask-WTF`'s `CSRFProtect` is a new dependency this course's constraints rule out.
Adding it is a whole-app change, not a profile-page one. This step therefore **stays consistent with
the existing forms rather than half-securing only the new ones**, and the gap is recorded here as a
known limitation and a follow-up.

## Rules for implementation

- **No SQLAlchemy or ORMs.** Use the `sqlite3` connection returned by `get_db()`, opened with `with`
  or closed in a `finally` block.
- **Parameterised queries only.** No f-strings, `%` formatting, or `.format()` in any SQL string —
  including the `UPDATE`s. Every value is a `?` placeholder.
- **Passwords hashed with werkzeug.** `generate_password_hash` to store, `check_password_hash` to
  verify. Never compare a plaintext password to a stored value with `==`, and never log or echo one.
- **Use CSS variables — never hardcode hex values.** The new `.profile-notice` rule must be built
  from existing tokens: `--accent-light` for the background, `--accent` for the text, `--border` for
  the rule, `--radius-sm` for the radius. `.auth-error` at `style.css:556-565` is a **pre-existing**
  token violator (`border: 1px solid #f5c6c2`) — reuse the class, do not "fix" it, and do not copy
  its hex into anything new. Do not add a second stylesheet and do not use inline `style=`.
- **All templates extend `base.html`.** `profile.html` already does; do not introduce a partial, an
  include, or a second layout.
- **Read identity only from the session.** Both handlers take the target row's id from
  `session["user_id"]`. Neither reads an id from `request.form`, `request.args`, or the URL path, and
  neither gains a `<int:id>` converter. A `POST /profile/edit` carrying `user_id=2` in its body must
  update the session's own user, not user 2.
- **Use `POST`/`Redirect`/`GET` on the success path.** A successful submit ends in
  `redirect(url_for("profile", notice="..."))`, never a bare `render_template` — otherwise a browser
  refresh re-submits the form. Validation failures render `profile.html` directly with `error=`,
  matching how `login()` and `register()` already behave.
- **Never echo the notice text from the query string.** Map an allow-list in the view:
  `{"profile": "Your profile has been updated.", "password": "Your password has been changed."}`,
  looked up with `NOTICES.get(request.args.get("notice", ""))`, yielding `None` for anything else.
  Interpolating the raw parameter would be a reflected-XSS hole and a trivially spoofable message.
- **Pass the failure back as `error=`, with `error_form=` saying which card owns it.** This keeps
  `CLAUDE.md`'s "pass an `error=` string to `render_template`" rule intact while letting one page
  hold two independent forms. `error_form` is `"profile"` or `"password"`, and is only ever set
  alongside a non-empty `error`.
- **Repopulate the edit form on failure, but never the password form.** `form_name` / `form_email`
  carry the submitted values back so a rejected email does not cost the user their typing.
  `current_password`, `new_password`, and `confirm_password` are **never** passed to the template
  and never rendered into a `value=` — a failed password change must present three empty boxes.
- **Validate the profile edit exactly as `register()` does.** Strip and lowercase the email, reject
  an empty name, reject a name over 80 characters, reject a malformed email via the same
  `partition("@")` shape check, and reject an email over 254 characters. Matching the existing
  messages word-for-word is deliberate: a user who hits the same rule in two places should read the
  same sentence.
- **Catch `sqlite3.IntegrityError` on the email update.** Render
  `"An account with that email already exists."` — the same string `register()` uses at
  `app.py:74`. Do **not** add a `SELECT ... WHERE email = ?` pre-check; it races, and the constraint
  does not.
- **Changing your email to your current email is a successful no-op, not an error.** SQLite permits
  a row to keep its own value under a `UNIQUE` constraint, so re-saving the form unchanged must
  report success. Do not add an equality short-circuit that changes the response.
- **Verify the current password before accepting a new one.** `check_password_hash` against the row
  read in this request; on mismatch render `"Your current password is incorrect."` and change
  nothing. This is the only thing standing between a borrowed session and a full account takeover.
- **Require the new password to be at least 8 characters and to match its confirmation.** The length
  rule is `register()`'s rule (`app.py:59-61`). Check confirmation **after** the current-password
  check, so a wrong current password is reported even when the confirmation also mismatches.
  Deliberately **not** required: a new password that differs from the old one. Rejecting reuse means
  comparing against the stored hash, which buys nothing here.
- **Keep the user signed in after a password change.** The session is **not** cleared and is not
  rotated: the user just proved they know the current password, so bouncing them to `/login` is
  friction with no security payoff at this scale. The success notice is the confirmation.
- **`change_password` must select `password_hash`, and this is the one place that is correct.** Step
  4's spec forbade it on the read path; that rule still holds for `profile()`. This route is
  different because it must verify the current password. Select it, use it, and let it go out of
  scope — it must never reach `render_template`.
- **Do not cache anything in the session.** `session["user_id"]` stays the only key the app sets.
  Notably, do **not** reach for `flash()`: `base.html` renders no flash block, so the message would
  be written to a session key, never displayed, and left behind to leak into an unrelated page.
- **Extract the page context into one helper, and let all three views share it.** `profile()`,
  `edit_profile()`, and `change_password()` all render the same page and therefore all need the same
  variables — the user row, the formatted `member_since`, the totals, and `has_expenses`. Build them
  once in a module-level helper (e.g. `_profile_context(user_id)`) that returns `None` when the row
  is gone, and have each view call it and `session.clear()` + redirect to `/login` on `None`. Do not
  copy the three Step 4 queries into two more handlers.
- **Handle the vanished-row case on the POST paths too, not just on `GET`.** A user whose row was
  deleted mid-session must get the same 302 to `/login` from `POST /profile/edit` that they get
  from `GET /profile` — never a `None`-subscripting 500.
- **The new routes are `POST`-only.** Register them as `methods=["POST"]`; `GET /profile/edit` and
  `GET /profile/password` must return **405**.
- **Keep the `app.py` style:** 4-space indent, **double-quoted strings only**, `snake_case` function
  names, the 66-dash banner comments, one connection per request closed in a `finally` block, and
  exactly one `commit()` per successful write.
- **Scope discipline (per `CLAUDE.md`).** While working on this step, do **not** touch `/login`,
  `/register`, or `/logout`; do not touch the three `/expenses/*` placeholders (Steps 7–9); do not
  implement expense CRUD; do not add a delete-account, avatar-upload, or email-verification feature;
  and do not move or renumber the `Placeholder routes — students will implement these` banner.
- **Ignore the `frontend-design` skill for this step.** `.claude/skills/frontend-design/SKILL.md` is
  committed in this repo and may load automatically on a UI task. Its guidance is generic and does
  not describe this project — it recommends a Lucide CDN script, a second stylesheet, a
  `#F7F8FA`/`#6366F1` palette, and `partials/` includes, all of which violate `CLAUDE.md`. Where it
  and `CLAUDE.md` disagree, `CLAUDE.md` and this spec win.

## Definition of done

- [ ] `python app.py` starts on port 5001 with no errors and no import-time traceback.
- [ ] With no cookie, `POST /profile/edit` and `POST /profile/password` both return a **302 whose
      `Location` is `/login`** — not a 500, and not a write.
- [ ] `GET /profile/edit` and `GET /profile/password` both return **405**.
- [ ] `POST /profile` still returns **405** — Step 4's contract is intact.
- [ ] Signing in as `demo@spendly.com` / `demo123` and requesting `GET /profile` returns **200**,
      and the page now shows both **`Edit profile`** and **`Change password`** cards below the
      existing Account card.
- [ ] Submitting the edit form with a new name (e.g. `Demo User Two`) returns **302 to
      `/profile?notice=profile`**, the page then shows **`Your profile has been updated.`**, the
      `<h1>` greeting updates, and the monogram avatar updates to the new initial.
- [ ] That name change **persists across a restart**: `SELECT name FROM users WHERE id = 1` returns
      the new value, and it survives `python app.py` being stopped and started again.
- [ ] Submitting the edit form with an email already belonging to another account renders
      `An account with that email already exists.` inside the **Edit profile** card, returns **200**
      (not 302), and leaves both rows unchanged —
      `SELECT COUNT(*) FROM users WHERE email = '<the other email>'` is still 1.
- [ ] Submitting the edit form with a blank name, a name over 80 characters, a malformed email, or
      an email over 254 characters each renders the matching message from `register()` inside the
      **Edit profile** card, and each leaves the row unchanged.
- [ ] On a rejected edit, the name and email boxes **come back populated** with what was typed — the
      user does not have to retype either field.
- [ ] Re-submitting the edit form with the user's **current** email and name is reported as success
      (302 with the notice), not as a duplicate-email error.
- [ ] Submitting the password form with the correct current password (`demo123`) and a new password
      of at least 8 characters returns **302 to `/profile?notice=password`** and shows
      **`Your password has been changed.`**
- [ ] After that change, signing out and signing in with the **new** password succeeds, and signing
      in with the **old** password (`demo123`) is rejected with `Invalid email or password.` —
      proving the hash was rewritten, not merely that a redirect fired.
- [ ] After a successful password change the user is **still signed in** — the follow-up `GET
      /profile` returns 200 rather than redirecting to `/login`.
- [ ] Submitting the password form with a **wrong** current password renders
      `Your current password is incorrect.` inside the **Change password** card and changes nothing:
      the old password still works on the next sign-in.
- [ ] Submitting with a new password shorter than 8 characters, or with a confirmation that does not
      match, renders the matching message and changes nothing.
- [ ] A wrong current password **and** a mismatched confirmation reports the **current-password**
      error, not the confirmation error (the check order is load-bearing).
- [ ] Viewing the source of `/profile` after a failed password change finds **no `value=` attribute**
      on any of the three password inputs, and the page source contains no `scrypt:` or
      `pbkdf2:` substring.
- [ ] `?notice=<script>alert(1)</script>` on `/profile` renders **no notice banner at all** — the
      allow-list rejected it — and produces no injected markup.
- [ ] Nothing but the signed-in user is reachable: posting `user_id=2` (or any other id) as an extra
      form field to either route updates **the session's own row and only that row**, leaving user 2
      untouched.
- [ ] A **stale session** — sign in as a throwaway user, then
      `DELETE FROM users WHERE email = '<that user>'` directly in SQLite — makes the next
      `POST /profile/edit` return a **302 to `/login`** with no traceback, and the navbar then shows
      the signed-out links (the session was cleared).
- [ ] A **brand-new account** with no expenses can load `/profile` and use both forms without error —
      confirming the Step 4 `COALESCE` summary still renders alongside the new cards.
- [ ] `GET /profile` with no cookie still returns **302 to `/login`**, and after the decorator
      refactor `url_for('profile')` still resolves — the navbar `My profile` link and the
      post-login redirect both still work.
- [ ] `/`, `/terms`, `/privacy`, `/login`, and `/register` all still return **200**, and `/logout`
      still returns **302**.
- [ ] Steps 2–3 still behave: `/register` rejects a duplicate email with `.auth-error`; `/login`
      rejects a wrong password with the generic message; while signed in, `/login` and `/register`
      still 302 to `/`.
- [ ] The other placeholders are intact: `/expenses/add`, `/expenses/<id>/edit`, and
      `/expenses/<id>/delete` still return their `"… — coming in Step N"` strings, and
      `"Profile page — coming in Step 4"` appears nowhere in `app.py`.
- [ ] **Tokens only:** the new `.profile-notice` rule in `static/css/style.css` contains no hex
      colour literal, and the `Profile page` section's only `#` characters are in its banner
      comments.
- [ ] **One stylesheet:** `static/css/style.css` is the only CSS file, `profile.html` contains no
      inline `style=` attribute and no `<style>` block, and no new `@media` block was added.
- [ ] **No new JS:** `profile.html` defines no `scripts` block, `static/js/main.js` is unchanged, and
      no `<script>` tag was added anywhere.
- [ ] **Responsive:** at 760px the page produces no horizontal scroll and the two new cards keep
      their padding; at 600px the label/value rows still stack and no input overflows its card.
- [ ] `pytest` runs clean (there are still no test files; this is a smoke check that nothing broke
      at import time).
