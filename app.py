import os
from datetime import datetime, date, time, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort
from werkzeug.security import generate_password_hash, check_password_hash
from database import init_db, get_db, seed_demo_data, book_slot, DatabaseError

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "local-development-only-change-me")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
init_db()
if os.getenv("SEED_DEMO_DATA", "true").lower() == "true":
    seed_demo_data()

def current_user():
    if "user_id" not in session:
        return None
    db = get_db()
    return db.execute("SELECT id, full_name, email, role, department_id FROM users WHERE id=?", (session["user_id"],)).fetchone()

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapped

def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("login"))
            if user["role"] not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapped
    return decorator

@app.context_processor
def inject_user():
    return {"logged_in_user": current_user()}

@app.get("/")
def index():
    return redirect(url_for("dashboard") if current_user() else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash("Welcome back, " + user["full_name"] + ".", "success")
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "error")
    return render_template("login.html")

@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.get("/dashboard")
@login_required
def dashboard():
    user = current_user()
    db = get_db()
    if user["role"] == "student":
        appointments = db.execute("""SELECT a.*, u.full_name AS advisor_name
            FROM appointments a JOIN users u ON u.id=a.advisor_id
            WHERE a.student_id=? ORDER BY a.start_time DESC""", (user["id"],)).fetchall()
        return render_template("student_dashboard.html", appointments=appointments)
    if user["role"] == "advisor":
        slots = db.execute("""SELECT * FROM availability_slots WHERE advisor_id=?
            ORDER BY start_time""", (user["id"],)).fetchall()
        appointments = db.execute("""SELECT a.*, u.full_name AS student_name
            FROM appointments a JOIN users u ON u.id=a.student_id
            WHERE a.advisor_id=? ORDER BY a.start_time DESC""", (user["id"],)).fetchall()
        return render_template("advisor_dashboard.html", slots=slots, appointments=appointments)
    return redirect(url_for("admin_dashboard"))

@app.get("/appointments/new")
@roles_required("student")
def new_appointment():
    db = get_db()
    slots = db.execute("""SELECT s.*, u.full_name AS advisor_name FROM availability_slots s
        JOIN users u ON u.id=s.advisor_id
        WHERE s.is_booked=0 AND s.start_time > ? ORDER BY s.start_time""",
        (datetime.utcnow().isoformat(timespec="minutes"),)).fetchall()
    return render_template("book.html", slots=slots)

@app.post("/appointments/book")
@roles_required("student")
def create_appointment():
    slot_id = request.form.get("slot_id", "")
    topic = request.form.get("topic", "").strip()
    if not slot_id or not topic:
        flash("Choose an available slot and enter a consultation topic.", "error")
        return redirect(url_for("new_appointment"))
    try:
        book_slot(int(slot_id), current_user()["id"], topic)
        flash("Appointment booked successfully.", "success")
    except DatabaseError as exc:
        flash(str(exc), "error")
    return redirect(url_for("dashboard"))

@app.post("/appointments/<int:appointment_id>/cancel")
@login_required
def cancel_appointment(appointment_id):
    user = current_user()
    db = get_db()
    appointment = db.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()
    if not appointment:
        abort(404)
    if user["role"] == "student" and appointment["student_id"] != user["id"]:
        abort(403)
    if user["role"] == "advisor" and appointment["advisor_id"] != user["id"]:
        abort(403)
    if user["role"] not in ("student", "advisor", "admin"):
        abort(403)
    db.execute("UPDATE appointments SET status='cancelled' WHERE id=?", (appointment_id,))
    db.execute("UPDATE availability_slots SET is_booked=0, version=version+1 WHERE id=?", (appointment["slot_id"],))
    db.commit()
    flash("Appointment cancelled.", "success")
    return redirect(url_for("dashboard"))

@app.route("/advisor/slots", methods=["GET", "POST"])
@roles_required("advisor")
def manage_slots():
    if request.method == "POST":
        try:
            start = datetime.fromisoformat(request.form["start_time"])
            end = start + timedelta(minutes=30)
            if start <= datetime.now() or start.minute not in (0, 30) or start.second or start.microsecond:
                raise ValueError()
            db = get_db()
            db.execute("""INSERT INTO availability_slots
                (advisor_id, start_time, end_time, is_booked, version)
                VALUES (?, ?, ?, 0, 1)""",
                (current_user()["id"], start.isoformat(timespec="minutes"), end.isoformat(timespec="minutes")))
            db.commit()
            flash("30-minute availability slot added.", "success")
        except (ValueError, KeyError):
            flash("Select a future start time on the hour or half-hour.", "error")
    return redirect(url_for("dashboard"))

@app.post("/appointments/<int:appointment_id>/notes")
@roles_required("advisor")
def add_notes(appointment_id):
    notes = request.form.get("notes", "").strip()
    db = get_db()
    result = db.execute("""UPDATE appointments SET notes=? WHERE id=? AND advisor_id=?""",
        (notes, appointment_id, current_user()["id"]))
    db.commit()
    if result.rowcount == 0:
        abort(404)
    flash("Consultation notes saved.", "success")
    return redirect(url_for("dashboard"))

@app.get("/admin")
@roles_required("admin")
def admin_dashboard():
    db = get_db()
    totals = {
        "students": db.execute("SELECT COUNT(*) FROM users WHERE role='student'").fetchone()[0],
        "advisors": db.execute("SELECT COUNT(*) FROM users WHERE role='advisor'").fetchone()[0],
        "appointments": db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0],
        "upcoming": db.execute("SELECT COUNT(*) FROM appointments WHERE status='booked' AND start_time > ?",
                               (datetime.utcnow().isoformat(timespec="minutes"),)).fetchone()[0],
    }
    appointments = db.execute("""SELECT a.*, s.full_name AS student_name, v.full_name AS advisor_name
        FROM appointments a JOIN users s ON s.id=a.student_id JOIN users v ON v.id=a.advisor_id
        ORDER BY a.start_time DESC LIMIT 50""").fetchall()
    return render_template("admin.html", totals=totals, appointments=appointments)

@app.get("/api/availability")
@login_required
def api_availability():
    advisor_id = request.args.get("advisor_id", type=int)
    db = get_db()
    query = "SELECT id, advisor_id, start_time, end_time FROM availability_slots WHERE is_booked=0"
    params = []
    if advisor_id:
        query += " AND advisor_id=?"
        params.append(advisor_id)
    rows = db.execute(query + " ORDER BY start_time", params).fetchall()
    return jsonify([dict(row) for row in rows])

@app.errorhandler(403)
def forbidden(_):
    return render_template("error.html", code=403, message="You do not have permission to access this page."), 403

@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="The requested page was not found."), 404

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG") == "1")
