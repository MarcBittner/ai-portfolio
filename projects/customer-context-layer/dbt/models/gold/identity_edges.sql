select d.record_a, d.record_b, d.reason from {{ ref('deterministic_edges') }} d
union all
select m.record_a, m.record_b,
       case when s.decision = 'approve' then 'steward approved' else 'score ' || m.score end
from {{ ref('match_candidates') }} m
cross join {{ ref('match_settings') }} t
left join {{ ref('steward_decisions') }} s using (record_a, record_b)
where s.decision = 'approve' or (s.decision is null and m.score >= t.auto_merge_at and not m.conflict)
