-- PostgreSQL: structured data with relationships and hard rules.
DROP TABLE IF EXISTS schedule, call_responses, waiting_list, visits, technicians, customers;

CREATE TABLE customers (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    phone       TEXT NOT NULL UNIQUE,          -- fake numbers only
    do_not_call BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE technicians (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE visits (                          -- what was booked originally, and its status
    id            INTEGER PRIMARY KEY,
    customer_id   INTEGER NOT NULL REFERENCES customers(id),
    technician_id INTEGER NOT NULL REFERENCES technicians(id),
    visit_date    DATE NOT NULL,
    slot          TEXT NOT NULL CHECK (slot IN ('09-11','11-13','14-16','16-18')),
    appliance     TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'booked'
                  CHECK (status IN ('booked','confirmed','rescheduled','cancelled','needs_human'))
);

CREATE TABLE waiting_list (
    id              INTEGER PRIMARY KEY,       -- lower id = waiting longer
    customer_id     INTEGER NOT NULL UNIQUE REFERENCES customers(id),
    appliance       TEXT NOT NULL,
    preferred_slots TEXT NOT NULL,             -- comma separated, best first
    status          TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting','offered'))
);

CREATE TABLE call_responses (                  -- one row per attempt, including no answer / wrong key
    id          SERIAL PRIMARY KEY,
    run_id      TEXT NOT NULL,
    visit_id    INTEGER NOT NULL REFERENCES visits(id),
    attempt     INTEGER NOT NULL,
    key_pressed TEXT,                          -- NULL when nobody answered
    outcome     TEXT NOT NULL,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- The final schedule and the single source of truth for who occupies a slot.
CREATE TABLE schedule (
    visit_date    DATE NOT NULL,
    technician_id INTEGER NOT NULL REFERENCES technicians(id),
    slot          TEXT NOT NULL CHECK (slot IN ('09-11','11-13','14-16','16-18')),
    customer_id   INTEGER NOT NULL REFERENCES customers(id),
    visit_id      INTEGER REFERENCES visits(id),   -- NULL for waiting-list customers
    status        TEXT NOT NULL,                   -- booked / confirmed / needs_review / pending_confirmation
    reason        TEXT NOT NULL,
    PRIMARY KEY (visit_date, technician_id, slot), -- a technician slot can be booked only once
    UNIQUE (visit_date, customer_id)               -- a customer gets only one slot a day
);
