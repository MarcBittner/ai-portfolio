-- Two Lakes schools stopped sending files three school days ago.
DELETE FROM landing_attendance
WHERE school_id IN (10, 11) AND school_date IN (SELECT school_date FROM calendar WHERE day_no > 17);
