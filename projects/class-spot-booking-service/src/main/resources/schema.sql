CREATE TABLE IF NOT EXISTS member (
  id INT PRIMARY KEY,
  name VARCHAR(40) NOT NULL,
  credits INT NOT NULL CHECK (credits >= 0)
);

CREATE TABLE IF NOT EXISTS class_session (
  id INT PRIMARY KEY,
  title VARCHAR(60) NOT NULL,
  studio VARCHAR(60) NOT NULL,
  starts_at TIMESTAMP WITH TIME ZONE NOT NULL,
  capacity INT NOT NULL CHECK (capacity > 0),
  credit_cost INT NOT NULL CHECK (credit_cost > 0),
  booked INT NOT NULL DEFAULT 0,
  CONSTRAINT never_oversold CHECK (booked >= 0 AND booked <= capacity)
);

-- active_key is NULL once cancelled, so the unique constraint allows re-booking but never two live rows.
CREATE TABLE IF NOT EXISTS booking (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  class_id INT NOT NULL REFERENCES class_session(id),
  member_id INT NOT NULL REFERENCES member(id),
  status VARCHAR(12) NOT NULL CHECK (status IN ('BOOKED', 'WAITLISTED', 'CANCELLED')),
  active_key VARCHAR(30) GENERATED ALWAYS AS (
    CASE WHEN status <> 'CANCELLED' THEN CAST(class_id AS VARCHAR) || ':' || CAST(member_id AS VARCHAR) END),
  CONSTRAINT one_live_booking UNIQUE (active_key)
);
CREATE INDEX IF NOT EXISTS booking_waitlist ON booking (class_id, status, id);

CREATE TABLE IF NOT EXISTS idempotency_key (
  request_key VARCHAR(80) PRIMARY KEY,
  class_id INT NOT NULL,
  member_id INT NOT NULL,
  booking_id INT
);

CREATE TABLE IF NOT EXISTS outbox (
  id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event VARCHAR(160) NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL,
  next_attempt_at TIMESTAMP WITH TIME ZONE NOT NULL,
  attempts INT NOT NULL DEFAULT 0,
  delivered_at TIMESTAMP WITH TIME ZONE
);
CREATE INDEX IF NOT EXISTS outbox_pending ON outbox (delivered_at, next_attempt_at);
