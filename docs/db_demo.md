# Database demo (STORAGE=memory)

## SQL: tomorrow's schedule by technician

```sql
-- Tomorrow's schedule, grouped by technician ("tomorrow" in India time).
SELECT t.name AS technician, s.slot, c.name AS customer, s.status, s.reason
FROM technicians t
LEFT JOIN schedule s ON s.technician_id = t.id
     AND s.visit_date = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
LEFT JOIN customers c ON c.id = s.customer_id
ORDER BY t.id, s.slot;
```

| technician | slot | customer | status |
|---|---|---|---|
| Ravi | 09-11 | Asha Verma | needs_review |
| Ravi | 11-13 | Kiran Das | pending_confirmation |
| Ravi | 14-16 | Lata Joshi | pending_confirmation |
| Ravi | 16-18 | Isha Menon | confirmed |
| Imran | 09-11 | Bharat Singh | needs_review |
| Imran | 11-13 | Esha Kapoor | needs_review |
| Imran | 14-16 | Harish Jain | needs_review |
| Imran | 16-18 | Mohan Pillai | pending_confirmation |
| Sunita | 09-11 | Gita Iyer | confirmed |
| Sunita | 11-13 | Farhan Ali | needs_review |
| Sunita | 14-16 | Neha Gupta | pending_confirmation |

## MongoDB: one saved document (`extractions`)

```json
{
  "run_id": "5df823fa",
  "visit_id": 9,
  "customer_id": 9,
  "data": {
    "appliance_problem": "AC thanda nahi kar raha",
    "landmark": "Metro station ke paas",
    "preferred_slot": "16-18",
    "time_certainty": "exact",
    "time_hint": "shaam 4 baje",
    "will_be_home": null,
    "wants_cancel": false,
    "urgent": false,
    "do_not_call": false
  },
  "error": null,
  "created_at": {
    "$date": "2026-12-27T08:09:14.377Z"
  },
  "_id": {
    "$oid": "6b30c7aa7aa6a5fd59d70c0a"
  }
}
```

## MongoDB: cases sent to a human

```js
db.decisions.find({ needs_human: true }, { _id: 0 }).sort({ urgent: -1, visit_id: 1 })
```

| visit | customer | urgent | reason |
|---|---|---|---|
| 5 | Esha Kapoor | True | Possible safety hazard reported: urgent human callback. |
| 1 | Asha Verma | False | No valid key after repeated menus: slot held for human follow-up. |
| 2 | Bharat Singh | False | No answer after all attempts: slot held until a person follows up. |
| 3 | Charu Nair | False | Customer will not be home: slot freed, human to rebook. |
| 4 | Deepak Rao | False | Wants another time but did not name one clear slot: human to rebook. |
| 6 | Farhan Ali | False | Confirmed for 11-13. FAQ had no answer to the customer's question. |
| 8 | Harish Jain | False | Asked not to be called again: confirm by a non-phone channel. |
