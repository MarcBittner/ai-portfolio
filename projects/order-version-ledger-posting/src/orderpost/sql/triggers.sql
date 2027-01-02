-- An entry is taken only when its two sides are equal.
CREATE TRIGGER entry_sides_equal BEFORE INSERT ON journal_entry
WHEN (SELECT count(*) = 0 OR sum(debit_cents) <> sum(credit_cents) FROM journal_line WHERE entry_id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'the two sides of the entry differ'); END;

-- Nothing posted is ever changed or deleted.
CREATE TRIGGER line_no_update BEFORE UPDATE ON journal_line
BEGIN SELECT RAISE(ABORT, 'a posted line is never changed'); END;
CREATE TRIGGER line_no_delete BEFORE DELETE ON journal_line
BEGIN SELECT RAISE(ABORT, 'a posted line is never deleted'); END;
CREATE TRIGGER entry_no_update BEFORE UPDATE ON journal_entry
BEGIN SELECT RAISE(ABORT, 'a posted entry is never changed'); END;
CREATE TRIGGER entry_no_delete BEFORE DELETE ON journal_entry
BEGIN SELECT RAISE(ABORT, 'a posted entry is never deleted'); END;
CREATE TRIGGER line_no_late BEFORE INSERT ON journal_line
WHEN EXISTS (SELECT 1 FROM journal_entry WHERE id = NEW.entry_id)
BEGIN SELECT RAISE(ABORT, 'no line is added to a posted entry'); END;
