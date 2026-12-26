"""Offline booking tool for an AI receptionist. Python 3.10+."""
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


def calendar(path):
    db = sqlite3.connect(path, timeout=5)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS openings(slot TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS reservations(
      request TEXT PRIMARY KEY, slot TEXT UNIQUE NOT NULL);
    """)
    return db


def book(db, request, slot, *, confirmed=False):
    """One calendar, fixed slots. request comes from a trusted application."""
    if not all(isinstance(x, str) and x.strip() for x in (request, slot)):
        raise ValueError("A request ID and slot are required")
    if confirmed is not True:
        return "ask_for_confirmation"
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT slot FROM reservations WHERE request=?", (request,)).fetchone()
            if prior:
                return "confirmed" if prior[0] == slot else "review_with_staff"
            if not db.execute("SELECT 1 FROM openings WHERE slot=?", (slot,)).fetchone():
                return "offer_another_time"
            saved = db.execute("INSERT INTO reservations VALUES (?,?) ON CONFLICT(slot) DO NOTHING",
                               (request, slot))
            return "confirmed" if saved.rowcount == 1 else "offer_another_time"
    except sqlite3.OperationalError:
        return "review_with_staff"


class Rehearsal(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "demo.db"
        self.db = calendar(self.path)
        self.addCleanup(self.db.close)
        self.db.executemany("INSERT INTO openings VALUES (?)", [("09:00Z",), ("10:00Z",)])
        self.db.commit()

    def test_confirmation(self):
        self.assertEqual(book(self.db, "r1", "09:00Z"), "ask_for_confirmation")
        self.assertEqual(self.db.execute("SELECT count(*) FROM reservations").fetchone()[0], 0)

    def test_unknown_time(self):
        self.assertEqual(book(self.db, "r1", "23:00Z", confirmed=True), "offer_another_time")

    def test_lost_response_and_conflict(self):
        self.assertEqual(book(self.db, "r1", "09:00Z", confirmed=True), "confirmed")
        other = calendar(self.path)
        self.addCleanup(other.close)
        self.assertEqual(book(other, "r1", "09:00Z", confirmed=True), "confirmed")
        self.assertEqual(book(other, "r2", "09:00Z", confirmed=True), "offer_another_time")
        self.assertEqual(book(other, "r1", "10:00Z", confirmed=True), "review_with_staff")
        self.assertEqual(other.execute("SELECT * FROM reservations").fetchall(), [("r1", "09:00Z")])

    def test_calendar_unavailable(self):
        self.db.execute("DROP TABLE openings")
        self.assertEqual(book(self.db, "r3", "10:00Z", confirmed=True), "review_with_staff")


if __name__ == "__main__":
    unittest.main(verbosity=2)
