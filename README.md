# Dental AI receptionist | Appointment booking and CRM recovery

A caller confirms a 9 a.m. cleaning. The connection drops after the calendar accepts it. Should the agent reserve another slot? This lab uses the same request ID to recover the first receipt. A delayed CRM update has its own retry path.

[Run the ElevenLabs, Telnyx and n8n lab](https://github.com/umairinam76/elevenlabs-telnyx-voice-agent) · [Book a 30-minute engineering consultation](https://calendly.com/umairinam76/30min)

## Reproduce the dental workflow

Clone this repository and run these commands in the root. Requires Python 3.10+ only.

```sh
python3 receptionist.py
python3 dental.py
python3 - <<'PY'
import sqlite3
from dental import setup, respond, sample, sync
db = setup(":memory:")
crm = sqlite3.connect(":memory:")
print(respond(db, sample(confirmed=False)))
print(respond(db, sample()))
print(respond(db, sample()))  # lost reply
print(respond(db, sample("call_B")))  # same chair
sync(db, crm)
print(crm.execute("SELECT * FROM visits").fetchall())
PY
```

Expect a confirmation question, two copies of the same receipt, an alternate-time offer and one CRM visit. The calendar and CRM are separate SQLite databases. All data is synthetic. No patient record, live telephone call or third-party CRM is involved.

## What the five additional tests protect

| Situation | Backend decision |
|---|---|
| Missing consent, extra fields or a string in place of a boolean | No reservation |
| Retry after reopening the database | Return the original receipt. Reject conflicting changes and competing callers. |
| Read-only calendar | Hand off without announcing a booking |
| CRM outage followed by lost acknowledgement | Replay the pending update using a unique external ID |
| Existing CRM entry points to another slot | Preserve both records for staff review |

A SQLite trigger queues the CRM update in the same transaction as the booking. A worker calls `sync` separately. The local demo runs this step explicitly. A deployed worker needs bounded retries, alerting and reconciliation. This is a fixed-slot, one-chair demonstration without clinical triage. For a real deployment, use trusted patient verification and an independent confirmation step, an authoritative scheduler, appropriate privacy review and a staffed fallback.

## Original booking tool

An offline booking tool for a phone agent. One synthetic calendar supports one appointment per slot. The prototype uses Python 3.10+ and SQLite, with no tokens, model API or phone calls.

```sh
python3 receptionist.py
```

Expected result: four passing tests. A second SQLite connection replays a reservation after a simulated lost reply. Run this from the repository root for an interactive example.

```python
from receptionist import calendar, book
db = calendar(":memory:")
with db:
    db.execute("INSERT INTO openings VALUES (?)", ("2027-01-05T09:00Z",))
print(book(db, "demo-1", "2027-01-05T09:00Z"))  # ask_for_confirmation
print(book(db, "demo-1", "2027-01-05T09:00Z", confirmed=True))  # confirmed
print(book(db, "demo-2", "2027-01-05T09:00Z", confirmed=True))  # offer_another_time
db.close()
```

## How to use the result

Caller → speech and dialogue service → trusted application checks → booking tool → spoken response.

| Result | Example response |
| --- | --- |
| ask_for_confirmation | Does Tuesday at nine work for you? |
| confirmed | Your appointment is booked. |
| offer_another_time | That time is unavailable. Can we look at another time? |
| review_with_staff | I can’t confirm this yet. Would you like help from the front desk? |

Only a trusted application should set confirmation after reading back the slot and obtaining the caller’s agreement. Authenticate the caller before showing existing data. Normalize slots to one canonical time zone, isolate each tenant and prevent overlapping variable-length sessions. With an external calendar, reconcile an ambiguous write against the provider before trying again. This example has no live integrations or medical logic.

[Clinic pilot guide](https://umair-portfolio-brown-one.vercel.app/blog/clinic-ai-receptionist) · [Discuss a project with Umair Inam](https://umair-portfolio-brown-one.vercel.app/voice-ai?utm_source=github&utm_medium=referral&utm_campaign=receptionist#consultation)
