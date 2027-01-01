-- Two reports that used the readings. `doubted` holds the instrument lives that need a second test:
-- empty gives each report as it was sent.
with first_test as (
    select r.serial, r.life, r.test_id, bool_and(abs((r.device_value - r.gauge_value) / m.range_max * 100)
                                                 <= m.limit_pct) as passed,
           min(r.tested_utc) as tested_utc
    from {readings} r
    join serials s using (serial)
    join models m using (model)
    group by r.serial, r.life, r.test_id
    qualify row_number() over (partition by r.serial, r.life order by min(r.tested_utc), r.test_id) = 1
),
passes as (
    select count(*) as instruments,
           count(*) filter (f.passed and d.serial is null) as passed_first
    from first_test f
    left join doubted d on d.serial = f.serial and d.life = f.life
),
held as (
    select distinct l.shipment_id
    from shipment_lines l
    join doubted d on d.serial = l.serial and d.life = l.life
),
deliveries as (
    select count(*) as deliveries,
           count(*) filter (s.delivered_on <= s.promised_on and h.shipment_id is null) as on_time
    from shipments s
    left join held h using (shipment_id)
    where s.delivered_on is not null
)
select passed_first, instruments, on_time, deliveries from passes, deliveries
