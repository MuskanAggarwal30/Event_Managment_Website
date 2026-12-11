import os
import secrets
import sqlite3
from datetime import date
from functools import wraps
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

# Set ADMIN_PASSWORD on the server. If not set, a random one is printed at startup.
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD") or secrets.token_urlsafe(8)
DATABASE = os.path.join(app.root_path, "events.db")
IMAGES = {"Music": "music.jpg", "Tech": "tech.jpg", "Art": "art.jpg"}

# ---------- OOP: one class that describes an event ----------
class Event:
    def __init__(self, id, name, date, venue, category, seats, booked=0):
        self.id = id
        self.name = name
        self.date = date
        self.venue = venue
        self.category = category
        self.seats = seats
        self.booked = booked

    @property
    def image(self):
        return IMAGES[self.category]

    @property
    def seats_left(self):
        return self.seats - self.booked

    @property
    def is_past(self):
        return self.date < date.today().isoformat()


# ---------- Database ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db:
        db.close()


def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, date TEXT NOT NULL, venue TEXT NOT NULL,
            category TEXT NOT NULL, seats INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS registrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
            name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL,
            tickets INTEGER NOT NULL,
            UNIQUE (event_id, email));
    """)
    if db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO events (name, date, venue, category, seats) VALUES (?, ?, ?, ?, ?)",
            [("Music Fest", "2027-05-10", "Delhi", "Music", 100),
             ("Tech Conference", "2027-05-15", "Noida", "Tech", 50),
             ("Art Exhibition", "2027-05-20", "Gurgaon", "Art", 30)])
    db.commit()


EVENT_QUERY = """
    SELECT e.*, COALESCE(SUM(r.tickets), 0) AS booked
    FROM events e LEFT JOIN registrations r ON r.event_id = e.id
"""


def all_events():
    rows = get_db().execute(EVENT_QUERY + " GROUP BY e.id ORDER BY e.date").fetchall()
    return [Event(**dict(row)) for row in rows]


def find_event(event_id):
    row = get_db().execute(EVENT_QUERY + " WHERE e.id = ? GROUP BY e.id", (event_id,)).fetchone()
    if row is None:
        abort(404)
    return Event(**dict(row))


# ---------- Security ----------
def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapper


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def check_csrf():
    if request.method == "POST":
        token = session.get("csrf")
        if not token or request.form.get("csrf") != token:
            abort(400)


# ---------- Validation ----------
def read_event_form():
    """Return (data, error) for the add and edit forms."""
    name = request.form.get("name", "").strip()
    venue = request.form.get("venue", "").strip()
    day = request.form.get("date", "")
    category = request.form.get("category", "")
    seats = request.form.get("seats", type=int)
    try:
        day = date.fromisoformat(day).isoformat()
    except ValueError:
        return None, "Please choose a valid date."
    if not name or not venue:
        return None, "Name and venue are required."
    if category not in IMAGES:
        return None, "Please choose a valid category."
    if seats is None or not 1 <= seats <= 100000:
        return None, "Seats must be between 1 and 100000."
    return (name, day, venue, category, seats), None


# ---------- Public pages ----------
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/events")
def events_page():
    return render_template("events.html", events=all_events(), categories=IMAGES)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        event = find_event(request.form.get("event", type=int))
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        tickets = request.form.get("tickets", type=int)

        if not name or "@" not in email:
            flash("Please enter a valid name and email.")
        elif not (phone.isdigit() and len(phone) == 10):
            flash("Phone number must be 10 digits.")
        elif tickets is None or not 1 <= tickets <= 10:
            flash("You can book 1 to 10 tickets.")
        elif event.is_past:
            flash("This event is already over.")
        else:
            db = get_db()
            db.execute("BEGIN IMMEDIATE")  # lock so two people cannot overbook
            if tickets > find_event(event.id).seats_left:
                db.rollback()
                flash("Not enough seats left.")
            else:
                try:
                    db.execute(
                        "INSERT INTO registrations (event_id, name, email, phone, tickets) "
                        "VALUES (?, ?, ?, ?, ?)", (event.id, name, email, phone, tickets))
                    db.commit()
                    flash("Registration Successful!")
                    return redirect(url_for("events_page"))
                except sqlite3.IntegrityError:
                    db.rollback()
                    flash("This email is already registered for this event.")

    open_events = [e for e in all_events() if not e.is_past and e.seats_left > 0]
    selected = request.values.get("event", type=int)
    return render_template("register.html", events=open_events, selected=selected)


# ---------- Admin ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if secrets.compare_digest(request.form.get("password", "").encode(), ADMIN_PASSWORD.encode()):
            session["is_admin"] = True
            return redirect(url_for("admin"))
        flash("Wrong password.")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/admin")
@admin_required
def admin():
    return render_template("admin.html", events=all_events(), categories=IMAGES)


@app.route("/admin/add", methods=["POST"])
@admin_required
def add_event():
    data, error = read_event_form()
    if error:
        flash(error)
    else:
        db = get_db()
        db.execute("INSERT INTO events (name, date, venue, category, seats) VALUES (?, ?, ?, ?, ?)", data)
        db.commit()
        flash("Event added.")
    return redirect(url_for("admin"))


@app.route("/admin/edit/<int:event_id>", methods=["GET", "POST"])
@admin_required
def edit_event(event_id):
    event = find_event(event_id)
    if request.method == "POST":
        data, error = read_event_form()
        if not error and data[4] < event.booked:
            error = f"{event.booked} seats are already booked."
        if error:
            flash(error)
        else:
            db = get_db()
            db.execute("UPDATE events SET name=?, date=?, venue=?, category=?, seats=? WHERE id=?",
                       data + (event_id,))
            db.commit()
            flash("Event updated.")
            return redirect(url_for("admin"))
    return render_template("edit.html", event=event, categories=IMAGES)


@app.route("/admin/delete/<int:event_id>", methods=["POST"])
@admin_required
def delete_event(event_id):
    db = get_db()
    db.execute("DELETE FROM events WHERE id = ?", (event_id,))
    db.commit()
    flash("Event deleted.")
    return redirect(url_for("admin"))


@app.route("/admin/registrations/<int:event_id>")
@admin_required
def registrations(event_id):
    rows = get_db().execute("SELECT * FROM registrations WHERE event_id = ?", (event_id,)).fetchall()
    return render_template("registrations.html", event=find_event(event_id), rows=rows)


with app.app_context():
    init_db()

if __name__ == "__main__":
    if not os.environ.get("ADMIN_PASSWORD"):
        print("Admin password for this run:", ADMIN_PASSWORD)
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
