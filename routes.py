"""Local edition of the Team 11 Boston condo app."""
import csv
import hmac
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

from flask import (
    Flask, abort, flash, g, jsonify, redirect, render_template, request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from model import available_zips, predict_breakdown


EXAMPLE_CONDO = {
    "zip": "02127", "beds": "2", "baths": "1.5", "sqft": "1200",
    "lotsize": "0", "garage": "1", "age": "80", "listmonth": "6",
}


def create_app(instance_dir=None):
    app = Flask(__name__, instance_path=str(instance_dir) if instance_dir else None)
    instance = Path(app.instance_path)
    instance.mkdir(parents=True, exist_ok=True)
    database = instance / "condos.sqlite3"
    with closing(sqlite3.connect(database)) as conn, conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password_hash TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS favorites (
                username TEXT NOT NULL REFERENCES users(username),
                mlsnum INTEGER NOT NULL, PRIMARY KEY (username, mlsnum)
            );
        """)
        conn.execute("INSERT OR IGNORE INTO settings VALUES ('session_key', ?)", (secrets.token_hex(32),))
        app.secret_key = conn.execute("SELECT value FROM settings WHERE name = 'session_key'").fetchone()[0]

    app.config.update(MAX_CONTENT_LENGTH=16_384, SESSION_COOKIE_SAMESITE="Lax")
    listings = {}
    with (Path(app.root_path) / "data" / "condos.csv").open(newline="") as source:
        for row in csv.DictReader(source):
            condo = {key: float(value) for key, value in row.items()}
            condo["mlsnum"] = int(condo["mlsnum"])
            listings[condo["mlsnum"]] = condo

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(database)
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        if "db" in g:
            g.db.close()

    @app.template_global()
    def csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(32)
        return session["csrf_token"]

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            expected = session.get("csrf_token")
            actual = request.form.get("csrf_token", "").encode()
            if not expected or not hmac.compare_digest(expected.encode(), actual):
                abort(400, "Reload the form and try again.")

    def home(**context):
        return render_template("index.html", zips=available_zips(), **context)

    @app.get("/index")
    @app.get("/")
    def index():
        return home()

    @app.get("/example")
    def example():
        return home(result=predict_breakdown(EXAMPLE_CONDO), defaults=EXAMPLE_CONDO)

    @app.post("/predict")
    def predict():
        try:
            result = predict_breakdown(request.form)
        except ValueError as exc:
            return home(error=str(exc)), 400
        return home(result=result)

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        if session.get("username"):
            return redirect(url_for("index"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            if not 1 <= len(username) <= 64 or "/" in username or username in {".", ".."}:
                flash("Enter a username of 1 to 64 characters without slashes.")
            elif not 1 <= len(password) <= 256 or password != request.form.get("password2"):
                flash("Enter matching passwords of 1 to 256 characters.")
            else:
                try:
                    with db():
                        db().execute("INSERT INTO users VALUES (?, ?)", (username, generate_password_hash(password)))
                except sqlite3.IntegrityError:
                    flash("That username already exists.")
                else:
                    flash("Account created. You can now log in.")
                    return redirect(url_for("login"))
        return render_template("signup.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            user = db().execute("SELECT password_hash FROM users WHERE username = ?", (username,)).fetchone()
            if user and check_password_hash(user[0], request.form.get("password", "")):
                session.clear()
                session["username"] = username
                return redirect(url_for("index"))
            flash("Unknown username or incorrect password.")
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("index"))

    @app.get("/load_data")
    def load_data():
        return jsonify(condos=list(listings.values()))

    @app.get("/info/<int:mlsnum>")
    def info(mlsnum):
        if mlsnum not in listings:
            abort(404)
        followed = db().execute(
            "SELECT 1 FROM favorites WHERE username = ? AND mlsnum = ?", (session.get("username"), mlsnum)
        ).fetchone()
        return render_template("info.html", condo=listings[mlsnum], followed=bool(followed))

    @app.get("/profile/<username>")
    def profile(username):
        if "username" not in session:
            return redirect(url_for("login"))
        if session["username"] != username:
            abort(403)
        rows = db().execute("SELECT mlsnum FROM favorites WHERE username = ? ORDER BY mlsnum", (username,))
        return render_template("profile.html", condos=[listings[row[0]] for row in rows if row[0] in listings])

    @app.post("/like/<int:mlsnum>", endpoint="like")
    @app.post("/unlike_info/<int:mlsnum>", endpoint="unlike_info")
    @app.post("/unlike_prof/<int:mlsnum>", endpoint="unlike_prof")
    def change_favorite(mlsnum):
        if "username" not in session:
            return redirect(url_for("login"))
        if mlsnum not in listings:
            abort(404)
        username = session["username"]
        with db():
            if request.endpoint == "like":
                db().execute("INSERT OR IGNORE INTO favorites VALUES (?, ?)", (username, mlsnum))
            else:
                db().execute("DELETE FROM favorites WHERE username = ? AND mlsnum = ?", (username, mlsnum))
        if request.endpoint == "unlike_prof":
            return redirect(url_for("profile", username=username))
        return redirect(url_for("info", mlsnum=mlsnum))

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5055)
