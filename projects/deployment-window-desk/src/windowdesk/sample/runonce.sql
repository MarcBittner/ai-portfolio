-- RunOnce 0147: close rate locks that ran out before this month
UPDATE [dbo].[RateLock] SET [Status] = N'Expired' WHERE [Status] = N'Active' AND [ExpiresOn] < '2026-06-01';
GO
INSERT INTO [dbo].[RunOnceHistory] ([ScriptId], [AppliedOn]) VALUES (147, GETDATE());
GO
