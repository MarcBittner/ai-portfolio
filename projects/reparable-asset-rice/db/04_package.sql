CREATE OR REPLACE PACKAGE rar_rice AS
  -- Interface: one line "msg_id|serial|status|YYYY-MM-DD" from a repair vendor.
  FUNCTION apply_feed(p_line IN VARCHAR2) RETURN VARCHAR2;
  -- Conversion: legacy_stage into assets; safe to run again.
  PROCEDURE convert_legacy;
  -- Report: assets past the vendor's contracted turnaround.
  FUNCTION overdue(p_as_of IN VARCHAR2) RETURN SYS_REFCURSOR;
END rar_rice;
/
CREATE OR REPLACE PACKAGE BODY rar_rice AS

  FUNCTION to_day(p_text VARCHAR2, p_mask VARCHAR2) RETURN DATE IS
  BEGIN
    RETURN TO_DATE(p_text, 'FX' || p_mask);
  EXCEPTION
    WHEN OTHERS THEN RETURN NULL;
  END;

  FUNCTION apply_feed(p_line IN VARCHAR2) RETURN VARCHAR2 IS
    v_msg    VARCHAR2(200) := REGEXP_SUBSTR(p_line, '([^|]*)(\||$)', 1, 1, NULL, 1);
    v_serial VARCHAR2(200) := REGEXP_SUBSTR(p_line, '([^|]*)(\||$)', 1, 2, NULL, 1);
    v_status VARCHAR2(200) := REGEXP_SUBSTR(p_line, '([^|]*)(\||$)', 1, 3, NULL, 1);
    v_date   DATE := to_day(REGEXP_SUBSTR(p_line, '([^|]*)(\||$)', 1, 4, NULL, 1), 'YYYY-MM-DD');
    v_row    assets%ROWTYPE;
    v_result VARCHAR2(20) := 'APPLIED';
    v_seen   PLS_INTEGER;
  BEGIN
    SELECT COUNT(*) INTO v_seen FROM feed_log WHERE msg_id = v_msg AND result = 'APPLIED';
    IF v_msg IS NULL OR v_serial IS NULL OR v_status IS NULL THEN
      v_result := 'BAD_LINE';
    ELSIF v_seen > 0 THEN
      v_result := 'DUPLICATE';
    ELSIF v_date IS NULL THEN
      v_result := 'BAD_DATE';
    ELSE
      BEGIN
        SELECT * INTO v_row FROM assets WHERE serial_no = v_serial FOR UPDATE;
        IF v_date < v_row.status_on THEN
          v_result := 'OUT_OF_ORDER';
        ELSE
          UPDATE assets SET status = v_status, status_on = v_date WHERE serial_no = v_serial;
        END IF;
      EXCEPTION
        WHEN NO_DATA_FOUND THEN v_result := 'UNKNOWN_SERIAL';
        WHEN OTHERS THEN
          IF SQLCODE IN (-20001, -2290, -12899) THEN v_result := 'ILLEGAL_MOVE';
          ELSE RAISE;
          END IF;
      END;
    END IF;
    INSERT INTO feed_log (msg_id, line, result)
    VALUES (NVL(SUBSTR(v_msg, 1, 30), '-'), NVL(SUBSTR(p_line, 1, 200), '-'), v_result);
    RETURN v_result;
  END apply_feed;

  PROCEDURE convert_legacy IS
    v_serial assets.serial_no%TYPE;
    v_status assets.status%TYPE;
    v_date   DATE;
    v_reason conv_errors.reason%TYPE;
    n        PLS_INTEGER;
  BEGIN
    DELETE FROM conv_errors;
    DELETE FROM asset_audit;
    DELETE FROM feed_log;
    DELETE FROM assets;
    FOR r IN (SELECT * FROM legacy_stage ORDER BY row_no) LOOP
      v_serial := UPPER(TRIM(r.old_serial));
      v_status := CASE r.stat_cd
        WHEN '1' THEN 'SHIPPED_IN' WHEN '2' THEN 'RECEIVED' WHEN '3' THEN 'IN_REPAIR'
        WHEN '4' THEN 'AWAITING_PARTS' WHEN '5' THEN 'REPAIRED' END;
      v_date := to_day(r.ship_dt, 'YYYYMMDD');
      v_reason := NULL;
      SELECT COUNT(*) INTO n FROM vendors WHERE vendor_code = UPPER(r.vendor);
      IF n = 0 THEN v_reason := 'UNKNOWN_VENDOR';
      ELSIF v_status IS NULL THEN v_reason := 'UNKNOWN_STATUS';
      ELSIF v_date IS NULL THEN v_reason := 'BAD_DATE';
      ELSE
        SELECT COUNT(*) INTO n FROM assets WHERE serial_no = v_serial;
        IF n > 0 THEN v_reason := 'DUPLICATE_SERIAL'; END IF;
      END IF;
      IF v_reason IS NULL THEN
        INSERT INTO assets VALUES (v_serial, r.part_no, UPPER(r.vendor), v_status, v_date, v_date);
      ELSE
        INSERT INTO conv_errors VALUES (r.row_no, v_reason);
      END IF;
    END LOOP;
  END convert_legacy;

  FUNCTION overdue(p_as_of IN VARCHAR2) RETURN SYS_REFCURSOR IS
    c SYS_REFCURSOR;
  BEGIN
    OPEN c FOR
      SELECT a.serial_no, a.part_no, a.vendor_code, a.status,
             TO_DATE(p_as_of, 'YYYY-MM-DD') - a.shipped_on AS days_out,
             TO_DATE(p_as_of, 'YYYY-MM-DD') - a.shipped_on - v.turnaround_days AS days_over
        FROM assets a JOIN vendors v ON v.vendor_code = a.vendor_code
       WHERE a.status <> 'RETURNED'
         AND a.shipped_on < TO_DATE(p_as_of, 'YYYY-MM-DD') - v.turnaround_days
       ORDER BY days_over DESC, a.serial_no;
    RETURN c;
  END overdue;
END rar_rice;
/
