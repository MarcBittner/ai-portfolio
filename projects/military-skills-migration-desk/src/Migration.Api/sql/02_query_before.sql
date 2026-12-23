-- Hours still current for each medic. The function around CompletedOn and the
-- per-member subquery stop SQL Server from seeking.
SELECT m.MemberId,
       (SELECT SUM(c.Hours) FROM dbo.TrainingCourse c
         WHERE c.MemberId = m.MemberId
           AND DATEADD(year, 5, c.CompletedOn) >= @AsOf) AS CountedHours
FROM dbo.ServiceMember m
WHERE LEFT(m.OccupationCode, 3) = '68W'
ORDER BY m.MemberId;
