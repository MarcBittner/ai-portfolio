ALTER TABLE runs ADD COLUMN team TEXT;
UPDATE runs SET team = owner;
