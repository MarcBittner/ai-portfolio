select
    claim.id                                        as claim_id,
    claim.policy_ref                                as policy_id,
    cast(claim.date_of_loss as date)                as loss_date,
    claim.status                                    as status,
    cast(claim.paid as decimal(14, 2))              as paid,
    cast(claim.case_reserve as decimal(14, 2))      as case_reserve
from read_json('{{ var("feed_dir") }}/claims.jsonl', format = 'newline_delimited',
    columns = {id: 'VARCHAR', policy_ref: 'VARCHAR', date_of_loss: 'VARCHAR', status: 'VARCHAR',
               paid: 'DOUBLE', case_reserve: 'DOUBLE'}) as claim
