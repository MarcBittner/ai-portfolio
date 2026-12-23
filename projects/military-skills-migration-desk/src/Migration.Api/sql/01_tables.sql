CREATE TABLE dbo.ServiceMember (
    MemberId int NOT NULL PRIMARY KEY,
    OccupationCode varchar(8) NOT NULL
);
CREATE TABLE dbo.TrainingCourse (
    CourseId int IDENTITY PRIMARY KEY,
    MemberId int NOT NULL REFERENCES dbo.ServiceMember (MemberId),
    Hours int NOT NULL CHECK (Hours > 0),
    CompletedOn date NOT NULL
);
