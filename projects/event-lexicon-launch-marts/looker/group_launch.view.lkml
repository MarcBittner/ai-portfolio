view: group_launch {
  sql_table_name: mart_group_launch_by_employer ;;

  dimension: employer { primary_key: yes  sql: ${TABLE}.employer ;; }
  measure: eligible { type: sum  sql: ${TABLE}.eligible ;; }
  measure: viewed { type: sum  sql: ${TABLE}.viewed ;; }
  measure: signed_up { type: sum  sql: ${TABLE}.signed_up ;; }
  measure: attended { type: sum  sql: ${TABLE}.attended ;; }
  measure: signed_up_after_email { type: sum  sql: ${TABLE}.signed_up_after_email ;; }
}
