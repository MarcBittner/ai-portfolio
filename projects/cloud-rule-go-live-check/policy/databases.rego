# Promise 2: every database can be brought back after a mistake.
# Two things have to hold: at least 7 days to go back to, and backups that survive deleting the database.
package golive

days_needed := 7

day_count(1) := "1 day"

day_count(n) := sprintf("%v days", [n]) if n != 1

unread_findings(s) := {f |
	some c in changes(s)
	c.type in unread_databases
	f := {
		"state": "open", "order": 5, "address": c.address, "attribute": "type", "value": c.type,
		"reason": sprintf("This rule does not read %s, so it cannot vouch for %s.", [c.type, s.holds]),
		"way_out": "Check this database by hand.",
	}
}

# ---- AWS ----------------------------------------------------------------

databases_aws(s) := unread_findings(s) | {f |
	some c in of_type(s, "aws_db_instance")
	some f in rds_findings(s, c)
}

retention(c) := "open" if {
	unknown(c, "backup_retention_period")
} else := "yes" if {
	c.change.after.backup_retention_period >= days_needed
} else := "no"

# delete_automated_backups is true unless somebody says otherwise.
outlives(c) := "open" if {
	unknown(c, "delete_automated_backups")
} else := "yes" if {
	c.change.after.delete_automated_backups == false
} else := "no"

survives(c) := or3(flag(c, "deletion_protection"), outlives(c))

rds_findings(s, c) := short_findings(s, c) | gone_findings(s, c)

short_findings(s, c) := {{
	"state": "bad", "order": 1, "address": c.address, "attribute": "backup_retention_period",
	"value": sprintf("%v", [object.get(c.change.after, "backup_retention_period", 0)]),
	"reason": sprintf("Only %s of backups are kept, so an older mistake in %s stays.", [day_count(object.get(c.change.after, "backup_retention_period", 0)), s.holds]),
	"way_out": "Set backup_retention_period to 7 or more.",
}} if {
	retention(c) == "no"
} else := {{
	"state": "open", "order": 3, "address": c.address, "attribute": "backup_retention_period", "value": "known only after apply",
	"reason": sprintf("Nobody set how many days of backups are kept for %s.", [s.holds]),
	"way_out": "Set backup_retention_period to 7 or more.",
}} if {
	retention(c) == "open"
} else := set()

gone_findings(s, c) := {{
	"state": "bad", "order": 2, "address": c.address, "attribute": "delete_automated_backups", "value": "true",
	"reason": sprintf("Deleting the database of %s would delete its backups with it.", [s.holds]),
	"way_out": "Turn on deletion_protection, or set delete_automated_backups to false.",
}} if {
	survives(c) == "no"
} else := {{
	"state": "open", "order": 4, "address": c.address, "attribute": "deletion_protection", "value": "known only after apply",
	"reason": sprintf("The plan cannot show whether the backups of %s survive a deletion.", [s.holds]),
	"way_out": "Set deletion_protection to a fixed value.",
}} if {
	survives(c) == "open"
} else := set()

# ---- Google -------------------------------------------------------------

databases_google(s) := unread_findings(s) | {f |
	some c in of_type(s, "google_sql_database_instance")
	some f in sql_findings(s, c)
}

settings_of(c) := object.get(c.change.after, ["settings", 0], {})

settings_unknown(c) := object.get(c.change.after_unknown, ["settings", 0], {}) if is_array(c.change.after_unknown.settings) else := {}

backup_of(c) := object.get(settings_of(c), ["backup_configuration", 0], {})

backup_unknown(c, key) if c.change.after_unknown.settings == true

backup_unknown(c, key) if settings_unknown(c).backup_configuration == true

backup_unknown(c, key) if settings_unknown(c).backup_configuration[0][key] == true

backup_flag(c, key) := "open" if {
	backup_unknown(c, key)
} else := "yes" if {
	backup_of(c)[key] == true
} else := "no"

setting_flag(c, key) := "open" if {
	settings_unknown(c)[key] == true
} else := "open" if {
	c.change.after_unknown.settings == true
} else := "yes" if {
	settings_of(c)[key] == true
} else := "no"

# MySQL goes back to a point in time with its binary log; PostgreSQL and SQL Server with their own switch.
log_switch(c) := "binary_log_enabled" if {
	startswith(value(c, "database_version"), "MYSQL")
} else := "point_in_time_recovery_enabled"

log_days(c) := "open" if {
	backup_unknown(c, "transaction_log_retention_days")
} else := "yes" if {
	backup_of(c).transaction_log_retention_days >= days_needed
} else := "no"

log_path := "settings.backup_configuration."

recovery_findings(s, c) := {{
	"state": "bad", "order": 1, "address": c.address, "attribute": concat("", [log_path, "enabled"]), "value": "false",
	"reason": sprintf("No backups are switched on for %s.", [s.holds]),
	"way_out": "Turn on backups and point-in-time recovery.",
}} if {
	backup_flag(c, "enabled") == "no"
} else := {{
	"state": "bad", "order": 1, "address": c.address, "attribute": concat("", [log_path, log_switch(c)]),
	"value": sprintf("%v", [object.get(backup_of(c), log_switch(c), null) == true]),
	"reason": sprintf("%s could only go back to last night's copy, not to the minute before a mistake.", [capital(s.holds)]),
	"way_out": sprintf("Set %s to true.", [log_switch(c)]),
}} if {
	backup_flag(c, log_switch(c)) == "no"
} else := {{
	"state": "bad", "order": 1, "address": c.address, "attribute": concat("", [log_path, "transaction_log_retention_days"]),
	"value": sprintf("%v", [backup_of(c).transaction_log_retention_days]),
	"reason": sprintf("Too few days of logs are kept to repair an older mistake in %s.", [s.holds]),
	"way_out": "Set transaction_log_retention_days to 7.",
}} if {
	log_days(c) == "no"
} else := {{
	"state": "open", "order": 3, "address": c.address, "attribute": concat("", [log_path, "transaction_log_retention_days"]),
	"value": "known only after apply",
	"reason": sprintf("Nobody set how many days of recovery logs are kept for %s.", [s.holds]),
	"way_out": "Set transaction_log_retention_days to 7.",
}} if {
	log_days(c) == "open"
} else := {{
	"state": "open", "order": 3, "address": c.address, "attribute": concat("", [log_path, "enabled"]), "value": "known only after apply",
	"reason": sprintf("The plan cannot show how %s are backed up.", [s.holds]),
	"way_out": "Write the backup settings as fixed values.",
}} if {
	and3(backup_flag(c, "enabled"), backup_flag(c, log_switch(c))) == "open"
} else := set()

capital(text) := concat("", [upper(substring(text, 0, 1)), substring(text, 1, -1)])

# The top-level deletion_protection only stops Terraform. The one inside settings stops everybody.
kept_after_delete(c) := or3(setting_flag(c, "deletion_protection_enabled"), setting_flag(c, "retain_backups_on_delete"))

delete_findings(s, c) := {{
	"state": "bad", "order": 2, "address": c.address, "attribute": "settings.deletion_protection_enabled", "value": "false",
	"reason": sprintf("Anyone with the console could delete the database of %s and its backups: only Terraform is stopped.", [s.holds]),
	"way_out": "Set deletion_protection_enabled to true inside settings.",
}} if {
	kept_after_delete(c) == "no"
} else := {{
	"state": "open", "order": 4, "address": c.address, "attribute": "settings.deletion_protection_enabled", "value": "known only after apply",
	"reason": sprintf("The plan cannot show whether the database of %s can be deleted.", [s.holds]),
	"way_out": "Set deletion_protection_enabled to a fixed value.",
}} if {
	kept_after_delete(c) == "open"
} else := set()

sql_findings(s, c) := recovery_findings(s, c) | delete_findings(s, c)
