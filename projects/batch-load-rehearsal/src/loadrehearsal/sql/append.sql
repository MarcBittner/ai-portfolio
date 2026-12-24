-- Add every row of the file.
INSERT INTO events SELECT * FROM incoming WHERE NOT is_deleted;
