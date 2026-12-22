DECLARE @db sysname = DB_NAME(), @job sysname = N'ParityDesk nightly expected outcomes';

IF EXISTS (SELECT 1 FROM msdb.dbo.sysjobs WHERE name = @job)
    EXEC msdb.dbo.sp_delete_job @job_name = @job;

EXEC msdb.dbo.sp_add_job @job_name = @job,
     @description = N'Recalculates what each claim should pay before the day''s acceptance testing.';
EXEC msdb.dbo.sp_add_jobstep @job_name = @job, @step_name = N'Refresh expected outcomes',
     @subsystem = N'TSQL', @database_name = @db, @command = N'EXEC dbo.usp_RefreshExpectedOutcomes;',
     @retry_attempts = 2, @retry_interval = 5;
EXEC msdb.dbo.sp_add_jobschedule @job_name = @job, @name = N'Nightly 01:00',
     @freq_type = 4, @freq_interval = 1, @active_start_time = 10000;
EXEC msdb.dbo.sp_add_jobserver @job_name = @job;
