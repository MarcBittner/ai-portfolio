INSERT dbo.ServiceMember (MemberId, OccupationCode)
SELECT value, CASE value % 100 WHEN 0 THEN '68W10' WHEN 1 THEN '25B10' WHEN 2 THEN '91B10' ELSE '11B10' END
FROM GENERATE_SERIES(1, 20000);
INSERT dbo.TrainingCourse (MemberId, Hours, CompletedOn)
SELECT m.value, 20 + (m.value * 7 + n.value) % 61, DATEADD(day, -((m.value * 97 + n.value * 331) % 7300), CAST('2026-12-01' AS date))
FROM GENERATE_SERIES(1, 20000) m CROSS JOIN GENERATE_SERIES(1, 40) n;
