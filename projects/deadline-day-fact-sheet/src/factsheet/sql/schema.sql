-- Layer 1: files as they came. Written once, never changed.
CREATE TABLE raw_shared  (name TEXT PRIMARY KEY, received TEXT, content TEXT);
CREATE TABLE raw_release (name TEXT PRIMARY KEY, received TEXT, content TEXT);
CREATE TABLE raw_limit   (name TEXT PRIMARY KEY, received TEXT, content TEXT);
CREATE TABLE raw_medical (name TEXT PRIMARY KEY, received TEXT, content TEXT);
-- Layer 2: claims in one form. One table per group of readers, so a connection can be refused a whole table.
CREATE TABLE claim_shared (claim_id TEXT, player TEXT, fact TEXT, question TEXT, value REAL, out_of REAL,
  unit TEXT, source TEXT, copy_of TEXT, replaces TEXT, entered TEXT, as_of TEXT, file TEXT, received TEXT);
CREATE TABLE claim_release (claim_id TEXT, player TEXT, word TEXT, released_at TEXT, file TEXT, received TEXT);
CREATE TABLE claim_limit   (claim_id TEXT, player TEXT, minutes INTEGER, released_at TEXT, file TEXT, received TEXT);
CREATE TABLE claim_medical (claim_id TEXT, player TEXT, note TEXT, fact TEXT, value REAL, entered TEXT, file TEXT, received TEXT);
