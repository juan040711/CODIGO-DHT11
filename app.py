from flask import Flask, jsonify, request
from flask_cors import CORS
import sqlite3
import random
import math
from datetime import datetime, timedelta, timezone

app = Flask(__name__)
CORS(app)

DB_PATH = "sensor_data.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS lecturas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            temperatura INTEGER NOT NULL,
            humedad INTEGER NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

    count = conn.execute("SELECT COUNT(*) FROM lecturas").fetchone()[0]
    if count == 0:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        registros = []
        for i in range(288):
            t = now - timedelta(minutes=10 * (288 - i))
            hora = t.hour
            base_temp = 24 + 8 * math.sin((hora - 6) * math.pi / 12)
            temp = int(base_temp + random.uniform(-1.5, 1.5))
            temp = max(18, min(45, temp))
            base_hum = 58 + 14 * math.cos((hora - 14) * math.pi / 12)
            hum = int(base_hum + random.uniform(-3, 3))
            hum = max(20, min(95, hum))
            registros.append((temp, hum, t.strftime("%Y-%m-%d %H:%M:%S")))
        conn.executemany(
            "INSERT INTO lecturas (temperatura, humedad, timestamp) VALUES (?,?,?)",
            registros
        )
        conn.commit()
    conn.close()

@app.route("/")
def index():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.route("/api/latest")
def latest():
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM lecturas ORDER BY timestamp DESC LIMIT 1"
    ).fetchone()
    conn.close()
    if row:
        return jsonify(dict(row))
    return jsonify({}), 404

@app.route("/api/history")
def history():
    horas = request.args.get("horas", 24, type=int)
    conn = get_db()
    rows = conn.execute("""
        SELECT temperatura, humedad,
               strftime('%Y-%m-%dT%H:%M:%S', timestamp) AS timestamp
        FROM lecturas
        WHERE timestamp >= datetime('now', ? || ' hours')
        ORDER BY timestamp ASC
    """, (f"-{horas}",)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route("/api/stats")
def stats():
    horas = request.args.get("horas", 24, type=int)
    conn = get_db()
    row = conn.execute("""
        SELECT
            ROUND(AVG(temperatura), 1) AS temp_avg,
            MIN(temperatura)           AS temp_min,
            MAX(temperatura)           AS temp_max,
            ROUND(AVG(humedad), 1)     AS hum_avg,
            MIN(humedad)               AS hum_min,
            MAX(humedad)               AS hum_max,
            COUNT(*)                   AS total
        FROM lecturas
        WHERE timestamp >= datetime('now', ? || ' hours')
    """, (f"-{horas}",)).fetchone()
    conn.close()
    return jsonify(dict(row))

@app.route("/api/insert", methods=["POST"])
def insert():
    data = request.get_json()
    temp = data.get("temperatura")
    hum  = data.get("humedad")
    if temp is None or hum is None:
        return jsonify({"error": "Faltan campos"}), 400
    conn = get_db()
    conn.execute(
        "INSERT INTO lecturas (temperatura, humedad) VALUES (?,?)",
        (int(temp), int(hum))
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True}), 201

if __name__ == "__main__":
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)