-- Invented data. Program rules are simplified and are not any market's tariff.
insert into programs values
 ('PJM-CAP','PJM capacity (emergency)',100,30,60, 5,4, 180.00, 220.00, 95.00),
 ('MISO-DR','MISO demand response',100,60,60, 5,4, 140.00, 120.00, 60.00),
 ('ERCOT-ERS','ERCOT emergency response',100,10,15, 5,4, 210.00, 150.00, 80.00);

insert into customers values (1,'Harbor Cold Storage',70),(2,'Northfield Medical Campus',65),(3,'Pine Ridge Plastics',75),(4,'Lakeside School District',60);

insert into sites values
 (1,1,'Freezer hall load curtailment','curtailment','PJM','MTR-44017','UA-10021',900,620,30,60,false),
 (2,1,'Yard battery','battery','PJM','MTR-44018','UA-10021',500,480,10,15,false),
 (3,2,'Standby generator B','generator','PJM','MTR-51220','UA-22870',1250,1100,30,60,false),
 (4,3,'Extrusion line curtailment','curtailment','PJM','MTR-60301','UA-33415',800,540,30,60,false),
 (5,4,'High school chiller load','curtailment','MISO','MTR-70112','UA-40990',220,85,45,60,false),
 (6,3,'Warehouse battery','battery','ERCOT','MTR-60344',null,400,380,10,15,false);

insert into enrollments values
 (1,'PJM-CAP','accepted',600,'seed-1','MKT-10001',date '2026-06-01'),
 (2,'PJM-CAP','accepted',450,'seed-2','MKT-10002',date '2026-06-01'),
 (4,'PJM-CAP','accepted',500,'seed-4','MKT-10004',date '2026-06-01');

-- Hourly load for 12:00 to 19:00 on weekdays; events cut it on 8 and 14 July.
insert into meter_intervals
select s.id, d.day + make_interval(hours => h),
       round((s.base
         + (extract(day from d.day)::int * 7 + s.id * 3) % 11 * s.base * 0.006
         + case when h between 14 and 17 then s.base * 0.04 else 0 end
         - case when d.day in (date '2026-07-08', date '2026-07-14') and h between 14 and 17 then s.cut else 0 end)::numeric, 1)
from (values (1,1800.0,640.0),(2,900.0,455.0),(4,1400.0,390.0)) as s(id, base, cut)
cross join (select d::date as day from generate_series(date '2026-06-29', date '2026-07-14', interval '1 day') d
            where extract(isodow from d) < 6) d
cross join generate_series(12,19) h;


insert into events values (1,'PJM-CAP',date '2026-07-14',14,18);
