import datetime
import os
import sqlite3

from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import get_db, init_db, seed_db

app = Flask(__name__)

# Development-only fallback. A real deployment must set SECRET_KEY in the
# environment (.env is gitignored) — this value signs the session cookie.
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")


# ------------------------------------------------------------------ #
# Database                                                            #
# ------------------------------------------------------------------ #

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    # A signed-in user has no business creating a second account.
    if session.get("user_id"):
        return redirect(url_for("landing"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Loose shape checks only — the UNIQUE constraint on users.email is the
        # real authority on duplicates, since a SELECT-then-INSERT would race.
        local, _, domain = email.partition("@")
        email_ok = bool(local) and bool(domain) and "." in domain

        error = None
        if not name:
            error = "Please enter your full name."
        elif len(name) > 80:
            error = "Full name must be 80 characters or fewer."
        elif not email_ok:
            error = "Please enter a valid email address."
        elif len(email) > 254:
            error = "Email address must be 254 characters or fewer."
        elif len(password) < 8:
            error = "Password must be at least 8 characters."

        if error:
            return render_template("register.html", error=error)

        con = get_db()
        try:
            con.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password)),
            )
            con.commit()
        except sqlite3.IntegrityError:
            return render_template(
                "register.html", error="An account with that email already exists."
            )
        finally:
            con.close()

        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    # Already signed in — send them home rather than prompting again.
    if session.get("user_id"):
        return redirect(url_for("landing"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            return render_template(
                "login.html", error="Please enter your email and password."
            )

        # Unknown email and wrong password deliberately share one message —
        # telling them apart would let this form be used to enumerate accounts.
        error = "Invalid email or password."

        con = get_db()
        try:
            row = con.execute(
                "SELECT id, name, password_hash FROM users WHERE email = ?",
                (email,),
            ).fetchone()
        finally:
            con.close()

        if row is None or not check_password_hash(row["password_hash"], password):
            return render_template("login.html", error=error)

        session["user_id"] = row["id"]

        # Land on the profile rather than the marketing page — the first thing a
        # freshly signed-in user should see is the page that proves they are in.
        return redirect(url_for("profile"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/profile")
def profile():
    # Same inline session check register() and login() already use. No decorator:
    # a login_required helper is worth it once Steps 7-9 add more protected routes.
    if not session.get("user_id"):
        return redirect(url_for("login"))

    con = get_db()
    try:
        user = con.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (session["user_id"],),
        ).fetchone()

        # The row is gone (database reset) while the cookie was still live. Treat it
        # as signed out rather than rendering a page full of None values.
        if user is None:
            session.clear()
            return redirect(url_for("login"))

        totals = con.execute(
            "SELECT COUNT(*) AS count, COALESCE(SUM(amount), 0) AS total "
            "FROM expenses WHERE user_id = ?",
            (user["id"],),
        ).fetchone()

        # Server-local by design; this project does no timezone handling.
        today = datetime.date.today()
        month = con.execute(
            "SELECT COUNT(*) AS count, COALESCE(SUM(amount), 0) AS total "
            "FROM expenses WHERE user_id = ? AND date >= ? AND date <= ?",
            (user["id"], today.replace(day=1).isoformat(), today.isoformat()),
        ).fetchone()
    finally:
        con.close()

    try:
        member_since = datetime.datetime.strptime(
            user["created_at"], "%Y-%m-%d %H:%M:%S"
        ).strftime("%B %Y")
    except (TypeError, ValueError):
        # A hand-edited or legacy row must not break the page.
        member_since = user["created_at"]

    return render_template(
        "profile.html",
        user=user,
        member_since=member_since,
        total_count=totals["count"],
        total_amount=f"{totals['total']:,.2f}",
        month_amount=f"{month['total']:,.2f}",
        has_expenses=totals["count"] > 0,
    )


@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
