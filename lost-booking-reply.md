# What a dental receptionist should say when a booking request times out

*Umair Inam · [Voice AI engineering](https://umair-portfolio-brown-one.vercel.app/voice-ai)*

A caller accepts Tuesday at nine. Your calendar commits the booking. The connection drops before the phone agent gets a response. On the next attempt, the calendar says the slot is taken.

Both “you’re booked” and “pick another time” could be wrong. The missing fact is who took the slot. Here is a way to recover that fact with Python and SQLite.

## Try the failure in a local database

Clone [the example](https://github.com/umairinam76/ai-receptionist-starter) and run the following in the directory that contains [dental.py](dental.py). Python 3.10 or newer is enough.

```python
from dental import setup, respond, sample

db = setup(":memory:")
respond(db, sample("call_A"))  # lose the response after commit

# Same request retried, a different caller, then a conflicting edit
print(respond(db, sample("call_A")))
print(respond(db, sample("call_B")))
print(respond(db, sample("call_A", slot="2027-01-05T09:30Z")))
```

Expected results:

```text
{'status': 'confirmed', 'receipt': 'call_A'}
{'status': 'offer_another_time'}
{'status': 'review_with_staff'}
```

The first retry recovers the receipt. The other caller learns only that the time is unavailable. Changing the slot under the original key sends the case to a person. Returning the old success for the changed slot would let a voice agent read back the wrong time.

## Store two separate guarantees

The reservation table in [receptionist.py](receptionist.py) has a primary key on the request and a unique constraint on the slot. The first protects a retry. The second protects the chair. An immediate transaction checks the original receipt before testing availability. The demo assumes one chair, fixed-duration visits and one booking per conversation.

A production application should derive the request key from an authenticated booking intent, tie it to the correct clinic and caller, and keep it stable through retries. A new event ID for every delivery would lose the link to the first attempt.

## When the CRM fails after the calendar succeeds

Insert a pending CRM task inside the calendar transaction. In [dental.py](dental.py), a trigger does that on every new reservation. Another worker reads the pending task, writes the visit under a unique external ID, checks the saved slot and then deletes the task.

Consider the interval between the CRM commit and the local delete. Killing the worker there leaves a pending task and an existing visit. The next worker verifies the same visit and clears the task. A mismatch stays visible for review. This design relies on an idempotent destination. If your vendor offers no equivalent guarantee, reconcile uncertain writes before sending another request.

```sh
python3 receptionist.py
python3 dental.py
```

The nine checks include a read-only calendar, a CRM outage, a missing acknowledgement and a conflicting receipt. They use synthetic records. The CRM is a second SQLite database. With a remote scheduling API you need a provider receipt or authoritative status lookup before confirming anything to a caller.

My acceptance test for a phone agent is simple. Drop its reply after the calendar writes. Replay the request. Check that the caller hears the original time, the chair is reserved once and the CRM eventually has one visit.

*Disclosure: This tutorial and its example code were developed with AI assistance. The examples were executed against local SQLite databases.*
