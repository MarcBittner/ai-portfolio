-- Same rows. The columns are left bare so both filters can use an index.
SELECT m.MemberId, SUM(c.Hours) AS CountedHours
FROM dbo.ServiceMember m
LEFT JOIN dbo.TrainingCourse c
       ON c.MemberId = m.MemberId
      AND c.CompletedOn >= DATEADD(year, -5, @AsOf)
WHERE m.OccupationCode LIKE '68W%'
GROUP BY m.MemberId
ORDER BY m.MemberId;
