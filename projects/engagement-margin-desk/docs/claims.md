| Sentence on the page | Check |
| --- | --- |
| Forecasts revenue, cost and margin from hours, rates and change orders | test_unapproved_work_costs_margin_and_approval_restores_it |
| A change order goes to the approver for its value | test_approval_limits |
| A milestone cannot be signed off without acceptance criteria | test_control_rules_refuse |
| Writes the steering committee report and a schedule file for Microsoft Project | test_declined_work_leaves_the_forecast, test_schedule_csv_does_not_start_a_formula (import into Microsoft Project itself not run) |
| All data is made up; no AI model is called; nothing is stored | data.py; engine.py imports only `copy` and `datetime`; api.py writes nothing |
