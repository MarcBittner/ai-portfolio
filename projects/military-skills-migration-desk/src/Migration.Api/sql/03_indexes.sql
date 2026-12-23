CREATE INDEX IX_ServiceMember_Code ON dbo.ServiceMember (OccupationCode);
CREATE INDEX IX_TrainingCourse_Member ON dbo.TrainingCourse (MemberId, CompletedOn) INCLUDE (Hours);
