CREATE TABLE charities (
  id            integer PRIMARY KEY,
  name          text NOT NULL,
  city          text NOT NULL,
  state         text NOT NULL,
  lat           real NOT NULL,
  lon           real NOT NULL,
  cold_storage  integer NOT NULL CHECK (cold_storage IN (0, 1)),
  weekly_capacity_lbs integer NOT NULL CHECK (weekly_capacity_lbs > 0),
  tax_status    text NOT NULL CHECK (tax_status IN ('active', 'revoked')),
  verified_until text NOT NULL,
  people_served integer NOT NULL
);

CREATE TABLE charity_categories (
  charity_id integer NOT NULL REFERENCES charities(id),
  category   text NOT NULL,
  PRIMARY KEY (category, charity_id)
);

CREATE TABLE donations (
  id          integer PRIMARY KEY,
  brand       text NOT NULL,
  product     text NOT NULL,
  category    text NOT NULL,
  lbs         integer NOT NULL CHECK (lbs > 0),
  value_per_lb real NOT NULL,
  cold_chain  integer NOT NULL CHECK (cold_chain IN (0, 1)),
  origin_city text NOT NULL,
  lat         real NOT NULL,
  lon         real NOT NULL,
  expires_on  text NOT NULL
);

CREATE TABLE allocations (
  id          integer PRIMARY KEY,
  donation_id integer NOT NULL REFERENCES donations(id),
  charity_id  integer NOT NULL REFERENCES charities(id),
  lbs         integer NOT NULL CHECK (lbs > 0),
  status      text NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'booked', 'picked_up', 'delivered')),
  UNIQUE (donation_id, charity_id)
);

CREATE TABLE events (
  id            integer PRIMARY KEY,
  allocation_id integer NOT NULL REFERENCES allocations(id),
  from_status   text,
  to_status     text NOT NULL,
  at            text NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE VIEW donation_inventory AS
SELECT d.*, d.lbs - COALESCE(sum(a.lbs), 0) AS lbs_unallocated
FROM donations d LEFT JOIN allocations a ON a.donation_id = d.id
GROUP BY d.id;

CREATE VIEW charity_load AS
SELECT c.id AS charity_id, c.weekly_capacity_lbs - COALESCE(sum(a.lbs) FILTER (WHERE a.status <> 'delivered'), 0) AS free_lbs
FROM charities c LEFT JOIN allocations a ON a.charity_id = c.id
GROUP BY c.id;
