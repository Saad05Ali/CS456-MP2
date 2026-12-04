import os
import secrets
import sqlite3
import time
from functools import wraps
from flask import Flask, current_app, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

# ----- (Section 1, Test Data and users.)
COOKIE = "sid"
IDLE_TIMEOUT = 30 * 60  # SR6: 30 minutes

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT, role TEXT);
CREATE TABLE IF NOT EXISTS sessions (sid TEXT PRIMARY KEY, user_id INTEGER, last_seen REAL);
CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY, owner_id INTEGER, name TEXT, quantity INTEGER);
"""
USERS = [("user1", "user1pass", "user"), ("user2", "user2pass", "user"), ("admin", "adminpass", "admin")]
ITEMS = [(1, "Laptop", 1), (1, "USB-C cables", 4), (2, "Camera", 1), (2, "Tripod", 2), (3, "Server keys", 3)]
# ----


# -----(starts sqllite database for requests and fills the data table.)
def db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DB_PATH"])
        g.db.row_factory = sqlite3.Row
    return g.db


def init_db(path):
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    if not conn.execute("SELECT 1 FROM users").fetchone():
        for u, p, r in USERS:
            conn.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                         (u, generate_password_hash(p), r))
        conn.executemany("INSERT INTO items (owner_id, name, quantity) VALUES (?, ?, ?)", ITEMS)
    conn.commit()
    conn.close()
# -----

# ----- (Creates a Random session ID) 
def now():
    return current_app.config["CLOCK"]()


def new_session(resp, user_id=None):
    sid = secrets.token_urlsafe(32)  # SR2: 256-bit random sid
    db().execute("INSERT INTO sessions VALUES (?, ?, ?)", (sid, user_id, now()))
    db().commit()
    resp.set_cookie(COOKIE, sid, httponly=True, samesite="Strict")
    return resp
# -----

# ----- (Authorizing Cases, ex: is the user logged on?)
def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.user is None:  # SR3: sid not in store or is anonymous send a 401.
            return jsonify(error="authentication required"), 401
        return view(*args, **kwargs)
    return wrapper


def json_body():
    """Writes must be JSON (blocks cross-site form CSRF). Returns None if not."""
    return request.get_json(silent=True) if request.is_json else None


def find_item(item_id):
    """SR4/SR5: only the owner or an admin can see an item; everyone else gets None (-> 404)."""
    item = db().execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if item and (item["owner_id"] == g.user["id"] or g.user["role"] == "admin"):
        return item
    return None
# -----

# ----- (App setup)
def create_app(db_path=None, clock=time.time):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or os.environ.get("DB_PATH", "inventory.db")
    app.config["CLOCK"] = clock
    init_db(app.config["DB_PATH"])

    @app.teardown_appcontext
    def close_db(_):
        if "db" in g:
            g.pop("db").close()

    @app.before_request
    def load_session():
        # SR6 + SR7: Delete sessions that aren't active for over 30 minutes before searching.
        db().execute("DELETE FROM sessions WHERE last_seen <= ?", (now() - IDLE_TIMEOUT,))
        g.session = g.user = None
        sid = request.cookies.get(COOKIE)
        if sid:
            g.session = db().execute("SELECT * FROM sessions WHERE sid = ?", (sid,)).fetchone()
        if g.session:
            db().execute("UPDATE sessions SET last_seen = ? WHERE sid = ?", (now(), sid))
            if g.session["user_id"]:
                g.user = db().execute("SELECT * FROM users WHERE id = ?", (g.session["user_id"],)).fetchone()
        db().commit()
# -----


# ----- (Anonymous sessions) Logging out will delete the session. Use "/" to use an anonymous session.
    @app.get("/")
    def index():
        resp = jsonify(message="11th hour inventory API - see README")
        return resp if g.session else new_session(resp)  # this is an anonymous session

    @app.post("/api/login")
    def login():
        data = json_body() or {}
        user = db().execute("SELECT * FROM users WHERE username = ?", (str(data.get("username")),)).fetchone()
        if not user or not check_password_hash(user["password_hash"], str(data.get("password"))):
            return jsonify(error="invalid username or password"), 401
        if g.session:  # SR1: deletes the old anonymous sid
            db().execute("DELETE FROM sessions WHERE sid = ?", (g.session["sid"],))
        resp = jsonify(user={"username": user["username"], "role": user["role"]})
        return new_session(resp, user["id"])  # SR2: brand new sid

    @app.post("/api/logout")
    def logout():
        if g.session:  # SR6/SR7: session will expire by removing from store.
            db().execute("DELETE FROM sessions WHERE sid = ?", (g.session["sid"],))
            db().commit()
        resp = jsonify(ok=True)
        resp.delete_cookie(COOKIE, httponly=True, samesite="Strict")  # SR8
        return resp

    @app.get("/api/items")
    @login_required
    def list_items():
        if g.user["role"] == "admin":
            rows = db().execute("SELECT * FROM items").fetchall()
        else:
            rows = db().execute("SELECT * FROM items WHERE owner_id = ?", (g.user["id"],)).fetchall()
        return jsonify(items=[dict(r) for r in rows])

    @app.post("/api/items")
    @login_required
    def create_item():
        data = json_body()
        if not data or not isinstance(data.get("name"), str) or not isinstance(data.get("quantity", 0), int):
            return jsonify(error="send JSON with name (text) and quantity (number)"), 400
        cur = db().execute("INSERT INTO items (owner_id, name, quantity) VALUES (?, ?, ?)",
                           (g.user["id"], data["name"][:100], data.get("quantity", 0)))
        db().commit()
        return jsonify(id=cur.lastrowid), 201

    @app.get("/api/items/<int:item_id>")
    @login_required
    def get_item(item_id):
        item = find_item(item_id)
        return jsonify(item=dict(item)) if item else (jsonify(error="not found"), 404)

    @app.put("/api/items/<int:item_id>")
    @login_required
    def update_item(item_id):
        item = find_item(item_id)
        if not item:
            return jsonify(error="not found"), 404  # SR4
        data = json_body()
        if data is None:
            return jsonify(error="send JSON"), 400
        name = data.get("name", item["name"])
        qty = data.get("quantity", item["quantity"])
        if not isinstance(name, str) or not isinstance(qty, int):
            return jsonify(error="name must be text, quantity a number"), 400
        db().execute("UPDATE items SET name = ?, quantity = ? WHERE id = ?", (name[:100], qty, item_id))
        db().commit()
        return jsonify(ok=True)  # SR5

    @app.delete("/api/items/<int:item_id>")
    @login_required
    def delete_item(item_id):
        if not find_item(item_id):
            return jsonify(error="not found"), 404  # SR4
        db().execute("DELETE FROM items WHERE id = ?", (item_id,))
        db().commit()
        return jsonify(ok=True)  # SR5
# ----- 

  
# ----- (Can be used only by admin) This lists all the users.
    @app.get("/api/admin/users")
    @login_required
    def admin_users():
        if g.user["role"] != "admin":
            return jsonify(error="forbidden"), 403
        rows = db().execute("SELECT id, username, role FROM users").fetchall()
        return jsonify(users=[dict(r) for r in rows])

    return app
# -----   

# ----- Starts the server!
if __name__ == "__main__":
    from waitress import serve
    print("Running at http://localhost:8000")
    serve(create_app(), host="127.0.0.1", port=8000)
# ----- 
