"""Storage. 'server' = PostgreSQL + MongoDB; 'memory' = SQLite + mongomock for a zero-setup demo."""
import json
import sqlite3
from datetime import datetime, timezone

from app import config


class Store:
    def __init__(self, mode: str | None = None):
        self.mode = mode or config.storage()
        if self.mode == "server":
            import psycopg
            from psycopg.rows import dict_row
            from pymongo import MongoClient
            self.sql = psycopg.connect(config.postgres_dsn(), autocommit=True, row_factory=dict_row)
            self.mongo = MongoClient(config.mongo_uri(), serverSelectionTimeoutMS=3000)[config.mongo_db()]
            self.duplicate_error = psycopg.errors.UniqueViolation
        else:
            import mongomock
            self.sql = sqlite3.connect(":memory:", isolation_level=None, check_same_thread=False)
            self.sql.row_factory = lambda cur, row: {c[0]: v for c, v in zip(cur.description, row)}
            self.mongo = mongomock.MongoClient()[config.mongo_db()]
            self.duplicate_error = sqlite3.IntegrityError

    # ---- SQL helpers ----
    def run(self, query: str, params: tuple = ()) -> list[dict]:
        if self.mode == "memory":
            query = query.replace("%s", "?")
            params = tuple(str(p) if hasattr(p, "isoformat") else p for p in params)
        cur = self.sql.execute(query, params)
        return cur.fetchall() if cur.description else []

    def reset(self) -> None:
        """Recreate tables, load the mock data and clear the Mongo collections."""
        schema = (config.ROOT / "sql" / "schema.sql").read_text()
        if self.mode == "server":
            self.sql.execute(schema)
        else:
            schema = schema.replace("SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
            drop, rest = schema.split(";", 1)
            for table in drop.split("EXISTS")[1].split(","):
                self.sql.execute(f"DROP TABLE IF EXISTS {table.strip()}")
            self.sql.executescript(rest)
        for name in ("transcripts", "extractions", "decisions"):
            self.mongo[name].delete_many({})

        data = json.loads((config.ROOT / "data" / "mock_data.json").read_text())
        for i, name in enumerate(data["technicians"], 1):
            self.run("INSERT INTO technicians VALUES (%s,%s)", (i, name))
        for i, name in enumerate(data["customers"], 1):
            self.run("INSERT INTO customers (id,name,phone) VALUES (%s,%s,%s)", (i, name, f"+91-00000-{i:05d}"))
        day = config.tomorrow()
        for customer_id, tech, slot, appliance in data["visits"]:
            self.run("INSERT INTO visits (id,customer_id,technician_id,visit_date,slot,appliance) "
                     "VALUES (%s,%s,%s,%s,%s,%s)", (customer_id, customer_id, tech, day, slot, appliance))
            self.book(tech, slot, customer_id, customer_id, "booked", "Original booking")
        for i, (customer_id, appliance, prefs) in enumerate(data["waiting_list"], 1):
            self.run("INSERT INTO waiting_list (id,customer_id,appliance,preferred_slots) VALUES (%s,%s,%s,%s)",
                     (i, customer_id, appliance, prefs))

    # ---- visits and schedule ----
    def get_visit(self, visit_id: int) -> dict:
        rows = self.run("SELECT v.*, c.name, c.do_not_call FROM visits v JOIN customers c ON c.id=v.customer_id "
                        "WHERE v.id=%s", (visit_id,))
        if not rows:
            raise ValueError(f"No visit with id {visit_id}")
        return {**rows[0], "visit_date": str(rows[0]["visit_date"])}

    def pending_visit_ids(self) -> list[int]:
        return [r["id"] for r in self.run("SELECT id FROM visits WHERE status='booked' AND visit_date=%s ORDER BY id",
                                          (config.tomorrow(),))]

    def book(self, technician_id, slot, customer_id, visit_id, status, reason) -> bool:
        """Insert a booking. The primary key makes a double booking impossible."""
        try:
            self.run("INSERT INTO schedule VALUES (%s,%s,%s,%s,%s,%s,%s)",
                     (config.tomorrow(), technician_id, slot, customer_id, visit_id, status, reason))
            return True
        except self.duplicate_error:
            return False

    def free_technicians(self, slot: str) -> list[int]:
        return [r["id"] for r in self.run(
            "SELECT id FROM technicians WHERE id NOT IN "
            "(SELECT technician_id FROM schedule WHERE visit_date=%s AND slot=%s) ORDER BY id",
            (config.tomorrow(), slot))]

    def move(self, visit_id: int, slot: str, reason: str) -> bool:
        """Move a visit to another slot in one UPDATE, so the old slot is never lost on failure."""
        for tech in self.free_technicians(slot):
            try:
                self.run("UPDATE schedule SET technician_id=%s, slot=%s, status='confirmed', reason=%s "
                         "WHERE visit_id=%s", (tech, slot, reason, visit_id))
                return True
            except self.duplicate_error:   # someone else took it just now; try the next technician
                continue
        return False

    def keep(self, visit_id: int, status: str, reason: str) -> None:
        self.run("UPDATE schedule SET status=%s, reason=%s WHERE visit_id=%s", (status, reason, visit_id))

    def release(self, visit_id: int) -> None:
        self.run("DELETE FROM schedule WHERE visit_id=%s", (visit_id,))

    def schedule(self) -> list[dict]:
        return self.run(
            "SELECT t.name AS technician, s.slot, c.name AS customer, s.status, s.reason FROM schedule s "
            "JOIN technicians t ON t.id=s.technician_id JOIN customers c ON c.id=s.customer_id "
            "WHERE s.visit_date=%s ORDER BY t.id, s.slot", (config.tomorrow(),))

    # ---- MongoDB ----
    def log(self, collection: str, document: dict) -> None:
        self.mongo[collection].insert_one({**document, "created_at": datetime.now(timezone.utc)})

    def cases_for_human(self) -> list[dict]:
        return list(self.mongo.decisions.find({"needs_human": True}, {"_id": 0}).sort(
            [("urgent", -1), ("visit_id", 1)]))
