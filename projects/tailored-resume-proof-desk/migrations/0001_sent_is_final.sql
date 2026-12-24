-- What an employer received is a record. No code path may rewrite it, so the database refuses.
CREATE FUNCTION refuse_sent_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_TABLE_NAME = 'application' THEN
    RAISE EXCEPTION 'application % was sent and cannot change', OLD.id USING ERRCODE = 'restrict_violation';
  END IF;
  IF EXISTS (SELECT 1 FROM application WHERE id = NEW.application_id AND sent_at IS NOT NULL) THEN
    RAISE EXCEPTION 'application % was sent and cannot change', NEW.application_id USING ERRCODE = 'restrict_violation';
  END IF;
  -- A line may not be moved out of a sent application either.
  IF TG_OP = 'UPDATE' AND EXISTS (SELECT 1 FROM application WHERE id = OLD.application_id AND sent_at IS NOT NULL) THEN
    RAISE EXCEPTION 'application % was sent and cannot change', OLD.application_id USING ERRCODE = 'restrict_violation';
  END IF;
  RETURN NEW;
END $$;
--> statement-breakpoint
CREATE TRIGGER sent_application_is_final BEFORE UPDATE ON application
  FOR EACH ROW WHEN (OLD.sent_at IS NOT NULL) EXECUTE FUNCTION refuse_sent_change();
--> statement-breakpoint
CREATE TRIGGER sent_lines_are_final BEFORE INSERT OR UPDATE ON tailored_line
  FOR EACH ROW EXECUTE FUNCTION refuse_sent_change();
