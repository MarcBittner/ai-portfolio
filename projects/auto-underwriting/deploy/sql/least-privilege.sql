-- Run as the database owner, after the schema has been created, then start the app with Db__Migrate=false.
-- The app reaches data only through stored procedures, so EXECUTE on schema uw is all its login needs:
-- it cannot read or edit a table directly, and cannot change the schema.
-- The demo reset destroys records and the seed procedure publishes lending rules, so both are denied:
-- run with Demo__Enabled=false.
IF DATABASE_PRINCIPAL_ID('underwriting_app') IS NULL CREATE ROLE underwriting_app;
GO
GRANT EXECUTE ON SCHEMA::uw TO underwriting_app;
GO
DENY EXECUTE ON uw.usp_DemoReset TO underwriting_app;
DENY EXECUTE ON uw.usp_SeedRuleSet TO underwriting_app;
GO
-- ALTER ROLE underwriting_app ADD MEMBER [<app user>];
