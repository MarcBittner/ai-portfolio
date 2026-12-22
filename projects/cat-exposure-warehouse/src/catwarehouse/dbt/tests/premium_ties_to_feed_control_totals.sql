-- every dollar the sender declared is either loaded or listed as held
with declared as (
    select source_system, sum(premium_total) as premium
    from read_csv('{{ var("feed_dir") }}/control_totals.csv', header = true,
        columns = {source_system: 'VARCHAR', premium_total: 'DECIMAL(16,2)'})
    group by source_system
),
received as (
    select source_system, sum(written_premium) as premium from (
        select * from {{ ref('stg_policy_admin') }}
        union all
        select * from {{ ref('stg_partner_bordereau') }}
    ) group by source_system
)
select d.source_system, d.premium as declared, r.premium as received
from declared d left join received r using (source_system)
where r.premium is distinct from d.premium
