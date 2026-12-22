CREATE TABLE physician (
    id INT NOT NULL PRIMARY KEY,
    last_name VARCHAR(60) NOT NULL,
    first_name VARCHAR(60) NOT NULL,
    degree CHAR(2) NOT NULL CHECK (degree IN ('MD', 'DO')),
    specialty VARCHAR(60) NOT NULL,
    stage VARCHAR(12) NOT NULL CHECK (stage IN ('Resident', 'Fellow', 'Practicing')),
    finish_year INT NULL,
    home_state CHAR(2) NOT NULL,
    needs_visa INT NOT NULL,
    opt_out_flag CHAR(1) NOT NULL,
    do_not_contact_on DATE NULL
);

CREATE TABLE state_license (
    physician_id INT NOT NULL REFERENCES physician (id),
    state CHAR(2) NOT NULL,
    PRIMARY KEY (physician_id, state)
);

CREATE INDEX ix_physician_specialty ON physician (specialty, finish_year);
