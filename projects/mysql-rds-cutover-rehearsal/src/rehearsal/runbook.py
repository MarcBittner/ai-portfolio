"""The runbook for the real move, generated from the rehearsal: RDS for MySQL commands plus an Ansible playbook.
The playbook is a starting point for review; it is not executed by this demo."""

from __future__ import annotations

PASS_NEEDED = ["preflight", "copy", "replicate", "freeze", "drain", "quiet", "verify", "reverse", "switch",
               "rollback-check", "rollback"]

PHASES = [
    ("preflight", "Convert non-InnoDB tables and add missing primary keys before the copy.",
     "ALTER TABLE legacy_zip ENGINE=InnoDB;\nALTER TABLE mailing_open ADD id BIGINT AUTO_INCREMENT PRIMARY KEY;"),
    ("copy", "Dump on-prem with its binlog position and load it into RDS.",
     "mysqldump --single-transaction --source-data=2 --set-gtid-purged=OFF --databases supporters | mysql -h $RDS_HOST"),
    ("replicate", "Make RDS follow on-prem (GTID mode on both).",
     "CALL mysql.rds_set_external_master_with_auto_position('$ONPREM_HOST',3306,'repl','$REPL_PASSWORD',1,0);\n"
     "CALL mysql.rds_start_replication;"),
    ("freeze", "Stop writes on-prem, then end every session that can bypass read_only.",
     "SET GLOBAL super_read_only=ON;\nSELECT id, user, command FROM information_schema.processlist;"),
    ("drain", "Wait until RDS has applied everything. Abort if it times out.",
     "SELECT WAIT_FOR_EXECUTED_GTID_SET('$ONPREM_GTID', 60);"),
    ("verify", "Compare the data, and confirm on-prem did not move since the freeze.",
     "SELECT @@GLOBAL.gtid_executed;\npt-table-checksum --databases supporters"),
    ("reverse", "Before any new write: make on-prem follow RDS. This is the rollback.",
     "CALL mysql.rds_stop_replication;\nCALL mysql.rds_reset_external_master;\n"
     "CALL mysql.rds_set_configuration('binlog retention hours', 72);\n-- on-prem:\n"
     "CHANGE REPLICATION SOURCE TO SOURCE_HOST='$RDS_HOST', SOURCE_USER='repl', SOURCE_PASSWORD='$REPL_PASSWORD',"
     " SOURCE_SSL=1, SOURCE_AUTO_POSITION=1;\nSTART REPLICA;"),
    ("switch", "Repoint the application and watch error rate and write volume.", "set DB_HOST=$RDS_HOST; reload the app"),
    ("rollback", "If it goes wrong: freeze RDS, drain on-prem, repoint back.",
     "-- RDS parameter group: read_only=1\nSELECT WAIT_FOR_EXECUTED_GTID_SET('$RDS_GTID', 60);\n"
     "STOP REPLICA;\nSET GLOBAL super_read_only=OFF;\nset DB_HOST=$ONPREM_HOST; reload the app"),
]

PLAYBOOK = """---
- name: Cut the supporter database over to RDS
  hosts: localhost
  gather_facts: false
  vars:
    drain_timeout_s: 60
  tasks:
    - name: Freeze writes on-prem
      community.mysql.mysql_variables:
        login_host: "{{ onprem_host }}"
        variable: super_read_only
        value: "ON"

    - block:
        - name: Read the freeze position
          community.mysql.mysql_query:
            login_host: "{{ onprem_host }}"
            query: SELECT @@GLOBAL.gtid_executed AS gtid
          register: frozen

        - name: Wait for RDS to apply it
          community.mysql.mysql_query:
            login_host: "{{ rds_host }}"
            query: SELECT WAIT_FOR_EXECUTED_GTID_SET(%s, %s) AS timed_out
            positional_args: ["{{ frozen.query_result[0][0].gtid }}", "{{ drain_timeout_s }}"]
          register: drain
          failed_when: drain.query_result[0][0].timed_out != 0

        - name: Confirm nothing wrote after the freeze
          community.mysql.mysql_query:
            login_host: "{{ onprem_host }}"
            query: SELECT @@GLOBAL.gtid_executed AS gtid
          register: after
          failed_when: after.query_result[0][0].gtid != frozen.query_result[0][0].gtid
      rescue:
        - name: Reopen on-prem
          community.mysql.mysql_variables:
            login_host: "{{ onprem_host }}"
            variable: super_read_only
            value: "OFF"
        - name: Stop here
          ansible.builtin.fail:
            msg: Cutover aborted before the application moved.
"""


def build(result: dict) -> dict:
    seen = {x["id"]: x for x in result["steps"]}
    lines = [f"# Cutover runbook (rehearsal verdict: {result['verdict']})", ""]
    if result["verdict"] != "GO":
        lines += [f"**Do not run this yet.** The rehearsal failed on: {result['cause']}.", ""]
    for n, (ident, what, command) in enumerate(PHASES, start=1):
        got = seen.get(ident) or seen.get(f"{ident}-check")
        state = "not rehearsed" if got is None else ("rehearsed, passed" if got["ok"] else "FAILED in rehearsal")
        lines += [f"## {n}. {what}", f"_{state}_" + (f": {got['evidence']}" if got else ""), "```sql", command, "```", ""]
    return {"markdown": "\n".join(lines), "ansible": PLAYBOOK}
