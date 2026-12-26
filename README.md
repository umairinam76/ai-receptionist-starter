# AI receptionist starter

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
