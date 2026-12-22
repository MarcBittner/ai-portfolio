CREATE OR ALTER PROCEDURE dbo.usp_PhysicianSearch
    @specialty VARCHAR(60) = NULL,
    @state CHAR(2) = NULL,
    @available_by INT = NULL,
    @sponsor_visa INT = 0,
    @today DATE,
    @sort NVARCHAR(200) = N'p.last_name, p.first_name, p.id'
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @sql NVARCHAR(MAX) = N'SELECT p.id, p.last_name, p.first_name, p.degree, p.specialty, p.stage, p.finish_year, p.home_state, p.needs_visa
    FROM physician p
    WHERE (@specialty IS NULL OR p.specialty = @specialty)
      AND (@state IS NULL OR p.home_state = @state OR EXISTS
           (SELECT 1 FROM state_license l WHERE l.physician_id = p.id AND l.state = @state))
      AND (@available_by IS NULL OR p.finish_year IS NULL OR p.finish_year <= @available_by)
      AND (@sponsor_visa = 1 OR p.needs_visa = 0)
      AND p.opt_out_flag = ''N''
      AND (p.do_not_contact_on IS NULL OR p.do_not_contact_on > @today)
    ORDER BY ' + @sort;
    EXEC sp_executesql @sql,
        N'@specialty VARCHAR(60), @state CHAR(2), @available_by INT, @sponsor_visa INT, @today DATE',
        @specialty, @state, @available_by, @sponsor_visa, @today;
END;
