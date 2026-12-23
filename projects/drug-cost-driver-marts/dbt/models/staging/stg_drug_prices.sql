-- Vendor NDCs arrive as 11 digits or as hyphenated 5-3-2; claims use 11 digits.
with normalised as (
    select distinct
        case when ndc like '%-%-%'
             then concat(split_part(ndc, '-', 1), lpad(split_part(ndc, '-', 2), 4, '0'), split_part(ndc, '-', 3))
             else ndc end as ndc,
        drug_name, therapeutic_class, equivalence_group, brand_generic,
        cast(unit_price as double) as unit_price,
        cast(effective_date as date) as effective_date
    from {{ source('raw', 'drug_file') }}
),
compared as (
    select *, lag(unit_price) over (partition by ndc order by effective_date) as previous_price
    from normalised
)
select
    c.ndc, c.drug_name, c.therapeutic_class, c.equivalence_group, c.brand_generic, c.effective_date,
    case when h.ndc is null then c.unit_price else c.previous_price end as unit_price,
    lead(c.effective_date) over (partition by c.ndc order by c.effective_date) as next_effective_date
from compared c
left join {{ source('raw', 'price_holds') }} h
    on h.ndc = c.ndc and h.effective_date = cast(c.effective_date as varchar)
