-- crm: one record per family (staging merges the extras)
select family from stg_families where crm_records > 1
