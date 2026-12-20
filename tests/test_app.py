import os
import tempfile
import pytest
from app import app
from database import init_db, seed_demo_data

@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = str(tmp_path / "test.db")
    monkeypatch.setenv("DATABASE_PATH", db_path)
    # Recreate schema in the temporary database.
    import database
    database.DB_PATH = db_path
    database.init_db()
    database.seed_demo_data()
    app.config.update(TESTING=True, SECRET_KEY="test")
    with app.test_client() as client:
        yield client

def login(client, email, password):
    return client.post("/login", data={"email": email, "password": password}, follow_redirects=True)

def test_student_can_login_and_see_dashboard(client):
    response = login(client, "student@edusync.local", "Student123!")
    assert response.status_code == 200
    assert b"Your advising" in response.data

def test_student_cannot_open_admin(client):
    login(client, "student@edusync.local", "Student123!")
    assert client.get("/admin").status_code == 403

def test_booking_creates_appointment(client):
    login(client, "student@edusync.local", "Student123!")
    response = client.get("/appointments/new")
    assert response.status_code == 200
    import database, sqlite3
    conn = sqlite3.connect(database.DB_PATH)
    slot_id = conn.execute("SELECT id FROM availability_slots WHERE is_booked=0 LIMIT 1").fetchone()[0]
    conn.close()
    response = client.post("/appointments/book", data={"slot_id":slot_id,"topic":"Course planning"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Appointment booked successfully" in response.data
