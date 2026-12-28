"""One synthetic dental chair. No patient data, external calls or medical advice."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3
import tempfile
import unittest

from receptionist import calendar, book

SLOTS = ("2027-01-05T09:00Z", "2027-01-05T09:30Z")


def setup(path):
    db = calendar(path)
    # The receipt and the obligation to update the CRM commit together.
    db.executescript("""
        CREATE TABLE IF NOT EXISTS outbox(
            request TEXT PRIMARY KEY, slot TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS queue_receipt AFTER INSERT ON reservations
        BEGIN
            INSERT INTO outbox VALUES (NEW.request, NEW.slot);
        END;
    """)
    with db:
        db.executemany("INSERT OR IGNORE INTO openings VALUES (?)", [(s,) for s in SLOTS])
    return db


def sync(db, crm, after_write=lambda: None):
    """Deliver at least once. The CRM accepts a unique external appointment ID."""
    for key, slot in db.execute("SELECT request, slot FROM outbox").fetchall():
        with crm:
            crm.execute("CREATE TABLE IF NOT EXISTS visits(id TEXT PRIMARY KEY, slot TEXT)")
            crm.execute("INSERT INTO visits VALUES (?,?) ON CONFLICT(id) DO NOTHING", (key, slot))
            if crm.execute("SELECT slot FROM visits WHERE id=?", (key,)).fetchone() != (slot,):
                raise ValueError("Mismatched CRM receipt. Reconcile with staff.")
        after_write()  # Simulate losing the acknowledgement after the remote commit.
        with db:
            db.execute("DELETE FROM outbox WHERE request=? AND slot=?", (key, slot))


def respond(db, body):
    if not isinstance(body, dict) or set(body) != {"request", "slot", "confirmed"}:
        return {"status": "review_with_staff"}
    key, slot = body["request"], body["slot"]
    if (not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,96}", key)
            or slot not in SLOTS or type(body["confirmed"]) is not bool):
        return {"status": "review_with_staff"}
    result = book(db, key, slot, confirmed=body["confirmed"])
    return {"status": result, **({"receipt": key} if result == "confirmed" else {})}


def sample(key="call_A", slot=SLOTS[0], confirmed=True):
    return dict(request=key, slot=slot, confirmed=confirmed)


class DentalTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "calendar.db"
        self.db = setup(self.path)
        self.crm = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.addCleanup(self.crm.close)

    def test_consent_and_schema(self):
        self.assertEqual(respond(self.db, sample(confirmed=False))["status"], "ask_for_confirmation")
        for bad in (sample(confirmed="true"), sample(slot="x"), dict(sample(), name="demo"), {}):
            self.assertEqual(respond(self.db, bad)["status"], "review_with_staff")
        self.assertEqual(self.db.execute("SELECT count(*) FROM reservations").fetchone(), (0,))

    def test_replay_after_restart(self):
        answer = respond(self.db, sample())
        self.assertEqual(answer, {"status": "confirmed", "receipt": "call_A"})
        with closing(setup(self.path)) as second:
            self.assertEqual(respond(second, sample()), answer)
            self.assertEqual(respond(second, sample("call_B"))["status"], "offer_another_time")
            self.assertEqual(respond(second, sample(slot=SLOTS[1]))["status"], "review_with_staff")
            self.assertEqual(second.execute("SELECT count(*) FROM outbox").fetchone(), (1,))

    def test_failure_before_commit(self):
        self.db.execute("PRAGMA query_only=ON")
        self.assertEqual(respond(self.db, sample())["status"], "review_with_staff")
        self.assertEqual(self.db.execute("SELECT count(*) FROM outbox").fetchone(), (0,))

    def test_crm_outage_then_lost_ack(self):
        respond(self.db, sample())
        self.crm.execute("PRAGMA query_only=ON")
        with self.assertRaises(sqlite3.OperationalError):
            sync(self.db, self.crm)
        self.crm.execute("PRAGMA query_only=OFF")
        def lost():
            raise TimeoutError
        with self.assertRaises(TimeoutError):
            sync(self.db, self.crm, lost)
        self.assertEqual(self.db.execute("SELECT count(*) FROM outbox").fetchone(), (1,))
        sync(self.db, self.crm)
        self.assertEqual(self.crm.execute("SELECT * FROM visits").fetchall(), [("call_A", SLOTS[0])])
        self.assertEqual(self.db.execute("SELECT count(*) FROM outbox").fetchone(), (0,))

    def test_conflicting_receipt(self):
        respond(self.db, sample())
        self.crm.execute("CREATE TABLE visits(id TEXT PRIMARY KEY, slot TEXT)")
        self.crm.execute("INSERT INTO visits VALUES ('call_A','other')")
        with self.assertRaises(ValueError):
            sync(self.db, self.crm)
        self.assertEqual(self.db.execute("SELECT count(*) FROM outbox").fetchone(), (1,))


if __name__ == "__main__":
    unittest.main(verbosity=2)
