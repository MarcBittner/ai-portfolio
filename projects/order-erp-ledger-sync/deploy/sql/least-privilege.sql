-- Run as the database owner, after the schema has been created, then start the app with Db__Migrate=false.
-- The app reaches data only through stored procedures, so EXECUTE is all its login needs:
-- it cannot read or edit a table directly, and cannot change the schema.
-- The demo reset button needs ALTER rights and does not work under this login.
IF DATABASE_PRINCIPAL_ID('order_ledger_app') IS NULL CREATE ROLE order_ledger_app;
GO
GRANT EXECUTE ON SCHEMA::dbo TO order_ledger_app;
GO
-- ALTER ROLE order_ledger_app ADD MEMBER [<app user>];
