namespace Desk.Data;

public static class Seed
{
    // Invented traffic. Medication pass started failing 75 minutes ago; chart search has been mildly slow for 7 hours.
    public const string Sql = """
        insert into service values
          ('emar', 'Medication pass (eMAR)', 'EHR', 0.999, 'Dose records saved in under 2 s', 1),
          ('chart', 'Resident chart', 'EHR', 0.995, 'Charts that open without error', 2),
          ('clock', 'Shift clock-in', 'WFM', 0.999, 'Punches accepted first time', 3),
          ('schedule', 'Staff scheduling', 'WFM', 0.99, 'Schedule pages loaded in under 3 s', 4);

        insert into slo_bucket (service_id, at, total, good)
        select s.id, date_trunc('minute', now()) - make_interval(mins => n * 5), total,
          total - round(total * case
            when s.id = 'emar' and n < 15 then 0.031
            when s.id = 'chart' and n < 84 then 0.036
            when s.id = 'schedule' and n between 6 and 9 then 0.2
            else (1 - s.target) * 0.25 end)::bigint
        from service s cross join generate_series(0, 8639) n
        cross join lateral (select (case s.id when 'emar' then 2400 when 'chart' then 1800 when 'clock' then 4000 else 600 end)::bigint as total) t;

        insert into resident(name, community) values
          ('Harold Quimby', 'Maple Court'), ('Ines Varga', 'Maple Court'), ('Otto Brandt', 'Harbor House'),
          ('Pearl Nakamura', 'Harbor House'), ('Luis Ferreira', 'Willow Terrace'), ('Dorothea Lind', 'Willow Terrace');

        insert into med_order(resident_id, medication, dose, due)
        select r.id, m.medication, m.dose, m.due from resident r cross join (values
          ('Metformin', '500 mg', '08:00'), ('Lisinopril', '10 mg', '08:00'), ('Acetaminophen', '650 mg', '12:00'),
          ('Atorvastatin', '20 mg', '20:00')) m(medication, dose, due);

        insert into ops_task(name, team, per_month, minutes, runbook, alert, access, owner) values
          ('Re-send stuck pharmacy interface messages', 'EHR', 22, 25, true, false, false, 'Product team'),
          ('Rebuild a broken development environment', 'EHR', 9, 90, false, false, true, 'Product team'),
          ('Restart the payroll export job', 'WFM', 6, 30, true, true, false, 'Product team'),
          ('Renew TLS certificates', 'Shared', 2, 40, true, true, true, 'Product team'),
          ('Restore a single community''s deleted shifts', 'WFM', 3, 60, false, true, false, 'Product team'),
          ('Watch database disk space', 'Shared', 4, 20, true, true, true, 'SRE');
        """;
}
