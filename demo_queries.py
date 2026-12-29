"""Demo queries required by the assignment.
Run: python demo_queries.py
Shows PostgreSQL schema, schedule by technician, and MongoDB human cases.
"""
from app.db import get_pg, get_mongo

conn = get_pg()
cur = conn.cursor()

print("=== PostgreSQL table schema: final_schedule ===")
cur.execute("""
    SELECT column_name, data_type
    FROM information_schema.columns
    WHERE table_name = 'final_schedule'
    ORDER BY ordinal_position
""")
for column, dtype in cur.fetchall():
    print(f"{column}: {dtype}")

print("\n=== Tomorrow's schedule by technician ===")
cur.execute("""
    SELECT t.name, f.slot, f.customer, f.appliance, f.area, f.source
    FROM final_schedule f
    JOIN technicians t ON t.id = f.technician_id
    ORDER BY t.name, f.slot
""")
for row in cur.fetchall():
    print(row)

cur.close()
conn.close()

print("\n=== MongoDB: one saved document ===")
db = get_mongo()
doc = db["transcripts"].find_one(sort=[("created_at", -1)])
print(doc)

print("\n=== MongoDB: cases sent to a human ===")
human_cases = db["transcripts"].find(
    {"$or": [{"status": "human"}, {"needs_human": True},
            {"details.needs_human": True}]},

    {"_id": 0, "customer_name": 1, "status": 1, "needs_human": 1, "decision": 1}
    
)
for case in human_cases:
    print(case)