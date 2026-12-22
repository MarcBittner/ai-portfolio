<!--- The page being replaced. --->
<cfquery name="docs" datasource="sourcing">
    SELECT p.id, p.last_name, p.first_name, p.degree, p.specialty, p.stage,
           p.finish_year, p.home_state, p.needs_visa
    FROM physician p
    WHERE p.opt_out_flag = 'N'
    <cfif len(form.specialty)>
        AND p.specialty = '#form.specialty#'
    </cfif>
    <cfif len(form.state)>
        AND (p.home_state = '#form.state#' OR EXISTS
             (SELECT 1 FROM state_license l WHERE l.physician_id = p.id AND l.state = '#form.state#'))
    </cfif>
    <cfif len(form.available_by)>
        AND (p.finish_year IS NULL OR p.finish_year <= #form.available_by#)
    </cfif>
    <cfif NOT form.sponsor_visa>
        AND p.needs_visa = 0
    </cfif>
    ORDER BY p.last_name, p.first_name, p.id
</cfquery>
