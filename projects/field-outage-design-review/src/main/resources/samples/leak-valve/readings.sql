create table valve_readings (
  device_id   uuid not null,
  seq         bigint not null,
  recorded_at timestamptz not null,
  litres_min  real not null,
  bar         real not null,
  primary key (device_id, seq)
);

insert into valve_readings (device_id, seq, recorded_at, litres_min, bar)
select * from unnest($1::uuid[], $2::bigint[], $3::timestamptz[], $4::real[], $5::real[])
on conflict (device_id, seq) do nothing;
