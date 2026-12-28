-- Tomorrow's schedule, grouped by technician ("tomorrow" in India time).
SELECT t.name AS technician, s.slot, c.name AS customer, s.status, s.reason
FROM technicians t
LEFT JOIN schedule s ON s.technician_id = t.id
     AND s.visit_date = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
LEFT JOIN customers c ON c.id = s.customer_id
ORDER BY t.id, s.slot;
