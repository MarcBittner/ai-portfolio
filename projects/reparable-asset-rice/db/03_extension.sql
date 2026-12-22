-- Extension object: no program, ad hoc SQL included, can move an asset except along an allowed path.
CREATE OR REPLACE TRIGGER assets_status_trg
BEFORE UPDATE OF status ON assets
FOR EACH ROW
DECLARE
  n PLS_INTEGER;
BEGIN
  SELECT COUNT(*) INTO n FROM allowed_moves
   WHERE from_status = :OLD.status AND to_status = :NEW.status;
  IF n = 0 THEN
    RAISE_APPLICATION_ERROR(-20001, 'ILLEGAL_MOVE ' || :OLD.status || ' to ' || :NEW.status);
  END IF;
  INSERT INTO asset_audit (serial_no, from_status, to_status, event_on)
  VALUES (:OLD.serial_no, :OLD.status, :NEW.status, :NEW.status_on);
END;
/
