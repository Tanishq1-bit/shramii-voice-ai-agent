import os
from datetime import datetime, timezone
from dotenv import load_dotenv
import psycopg2
from pymongo import MongoClient
from app.data import TECHNICIANS, VISITS, WAITING_LIST

load_dotenv()

def get_pg():
    return psycopg2.connect(os.getenv("DATABASE_URL"))

def get_mongo():
    client = MongoClient(os.getenv("MONGO_URI"))
    return client["shramii"]

def init_db():
    conn = get_pg()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS call_logs (
            id SERIAL PRIMARY KEY,
            customer_name TEXT,
            key_pressed TEXT,
            status TEXT,
            reason TEXT,
            preferred_slot TEXT,
            issue TEXT,
            landmark TEXT,
            sentiment TEXT,
            needs_human BOOLEAN,
            decision TEXT,
            created_at TIMESTAMP DEFAULT NOW()
        );
        ALTER TABLE call_logs ADD COLUMN IF NOT EXISTS landmark TEXT;

        CREATE TABLE IF NOT EXISTS customers (
            id SERIAL PRIMARY KEY,
            name TEXT UNIQUE,
            area TEXT,
            do_not_call BOOLEAN DEFAULT FALSE
        );

        CREATE TABLE IF NOT EXISTS technicians (
            id INT PRIMARY KEY,
            name TEXT,
            area TEXT
        );

        CREATE TABLE IF NOT EXISTS visits (
            id INT PRIMARY KEY,
            customer TEXT,
            appliance TEXT,
            area TEXT,
            slot TEXT,
            technician_id INT REFERENCES technicians(id),
            status TEXT DEFAULT 'scheduled'
        );

        CREATE UNIQUE INDEX IF NOT EXISTS no_double_booking
        ON visits (technician_id, slot)
        WHERE status = 'scheduled';

        CREATE TABLE IF NOT EXISTS waiting_list (
            id INT PRIMARY KEY,
            customer TEXT,
            appliance TEXT,
            area TEXT,
            preferred_slot TEXT,
            status TEXT DEFAULT 'waiting'
        );

        CREATE TABLE IF NOT EXISTS final_schedule (
            id SERIAL PRIMARY KEY,
            customer TEXT,
            appliance TEXT,
            area TEXT,
            slot TEXT,
            technician_id INT,
            source TEXT,
            created_at TIMESTAMP DEFAULT NOW()
        );

        CREATE UNIQUE INDEX IF NOT EXISTS no_double_booking_schedule
        ON final_schedule (technician_id, slot);
    """)
    conn.commit()
    cur.close()
    conn.close()
    print("Tables ready")

def seed_data():
    conn = get_pg()
    cur = conn.cursor()
    for person in VISITS + WAITING_LIST:
        cur.execute(
            "INSERT INTO customers (name, area) VALUES (%s,%s) ON CONFLICT (name) DO NOTHING",
            (person["customer"], person["area"]))
    for t in TECHNICIANS:
        cur.execute(
            "INSERT INTO technicians VALUES (%s,%s,%s) ON CONFLICT (id) DO NOTHING",
            (t["id"], t["name"], t["area"]))
    for v in VISITS:
        cur.execute(
            """INSERT INTO visits (id,customer,appliance,area,slot,technician_id)
               VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING""",
            (v["id"], v["customer"], v["appliance"], v["area"], v["slot"], v["technician_id"]))
    for w in WAITING_LIST:
        cur.execute(
            """INSERT INTO waiting_list (id,customer,appliance,area,preferred_slot)
               VALUES (%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING""",
            (w["id"], w["customer"], w["appliance"], w["area"], w["preferred_slot"]))
    conn.commit()
    cur.close()
    conn.close()
    print("Seeded customers, 3 technicians, 10 visits, 4 waiting list")

def save_result(result):
    details = result.get("details") or {}
    conn = get_pg()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO call_logs
        (customer_name, key_pressed, status, reason, preferred_slot,
         issue, landmark, sentiment, needs_human, decision)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (
        result.get("customer_name"),
        result.get("key_pressed"),
        result.get("status"),
        result.get("reason"),
        details.get("preferred_slot"),
        details.get("issue"),
        details.get("landmark"),
        details.get("sentiment"),
        details.get("needs_human"),
        result.get("decision"),
    ))
    conn.commit()
    cur.close()
    conn.close()

    db = get_mongo()
    doc = dict(result)
    doc["created_at"] = datetime.now(timezone.utc)
    db["transcripts"].insert_one(doc)
    print("Saved to PostgreSQL and MongoDB")

if __name__ == "__main__":
    init_db()
    seed_data()