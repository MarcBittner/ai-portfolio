-- Scores written back by the model, set against what then happened.
select
    case when cast(s.score as double) >= 0.6 then 'high' when cast(s.score as double) >= 0.3 then 'medium' else 'low' end as risk_band,
    count(*) as visits,
    round(avg(cast(s.score as double)) * 100, 1) as predicted_pct,
    round(100.0 * avg(case when f.followed_up_30d then 1 else 0 end), 1) as actual_pct
from {{ source('raw', 'model_scores') }} s
join {{ ref('ml_visit_features') }} f using (visit_id)
where f.label_complete
group by 1
