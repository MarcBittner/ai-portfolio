create table readings (
  id          bigint generated always as identity primary key,
  device_id   uuid not null,
  seq         bigint not null,
  recorded_at timestamptz not null,
  celsius     numeric(5, 2) not null,
  received_at timestamptz not null default now()
);

create index readings_by_time on readings (device_id, recorded_at desc);

-- the statement the store function runs for each reading
insert into readings (device_id, seq, recorded_at, celsius)
values ($1, $2, $3, $4);
