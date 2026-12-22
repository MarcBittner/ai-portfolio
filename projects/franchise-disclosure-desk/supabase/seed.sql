insert into app.brands (id, name, created_at) values
  ('10000000-0000-0000-0000-000000000001', 'Juniper Bowl Co.', now() - interval '21 days'),
  ('10000000-0000-0000-0000-000000000002', 'Northline Fitness', now() - interval '9 days');

insert into app.users (id, name, kind, state) values
  ('20000000-0000-0000-0000-000000000001', 'Priya Shah', 'brand', null),
  ('20000000-0000-0000-0000-000000000002', 'Elena Reyes', 'counsel', null),
  ('20000000-0000-0000-0000-000000000003', 'Dana Kim', 'candidate', 'California'),
  ('20000000-0000-0000-0000-000000000004', 'Marcus Hall', 'candidate', 'Washington'),
  ('20000000-0000-0000-0000-000000000005', 'Theo Brandt', 'brand', null);

insert into app.memberships values
  ('20000000-0000-0000-0000-000000000001', '10000000-0000-0000-0000-000000000001', 'owner'),
  ('20000000-0000-0000-0000-000000000002', '10000000-0000-0000-0000-000000000001', 'counsel'),
  ('20000000-0000-0000-0000-000000000005', '10000000-0000-0000-0000-000000000002', 'owner'),
  ('20000000-0000-0000-0000-000000000002', '10000000-0000-0000-0000-000000000002', 'counsel');

insert into app.documents (id, brand_id, title) values
  ('30000000-0000-0000-0000-000000000001', '10000000-0000-0000-0000-000000000001', '2027 franchise disclosure document'),
  ('30000000-0000-0000-0000-000000000002', '10000000-0000-0000-0000-000000000001', '2026 franchise disclosure document'),
  ('30000000-0000-0000-0000-000000000003', '10000000-0000-0000-0000-000000000002', '2027 franchise disclosure document');

insert into app.items (id, document_id, number, title, body, status) values
  ('40000000-0000-0000-0000-000000000005', '30000000-0000-0000-0000-000000000001', 5, 'Initial fees',
    'The initial franchise fee is $35,000, paid when you sign the franchise agreement. It is not refundable.', 'approved'),
  ('40000000-0000-0000-0000-000000000006', '30000000-0000-0000-0000-000000000001', 6, 'Other fees',
    'You pay a royalty of 6% of gross sales, weekly, and a brand fund contribution of up to 2%.', 'approved'),
  ('40000000-0000-0000-0000-000000000007', '30000000-0000-0000-0000-000000000001', 7, 'Estimated initial investment',
    'Your total estimated initial investment is $310,000 to $545,000.', 'approved'),
  ('40000000-0000-0000-0000-000000000019', '30000000-0000-0000-0000-000000000001', 19, 'Financial performance representations',
    'Our shops average $900,000 in yearly sales, so you can expect to earn back your investment within two years.', 'in_review');

insert into app.items (document_id, number, title, body, status)
select '30000000-0000-0000-0000-000000000002', number, title,
  case number
    when 5 then 'The initial franchise fee is $30,000, paid when you sign the franchise agreement. It is not refundable.'
    when 6 then 'You pay a royalty of 6% of gross sales, weekly.'
    when 7 then 'Your total estimated initial investment is $285,000 to $490,000.'
    else 'We do not make any representations about a franchisee''s future financial performance.'
  end, 'approved'
from app.items where document_id = '30000000-0000-0000-0000-000000000001';

insert into app.items (document_id, number, title, body) values
  ('30000000-0000-0000-0000-000000000003', 5, 'Initial fees', 'The initial franchise fee is $42,500.');

insert into app.addenda (document_id, state, body)
select d, s, b from (values
  ('California', 'California addendum: California law may override the termination and non-renewal terms in Item 17.'),
  ('Washington', 'Washington addendum: the Washington Franchise Investment Protection Act prevails where the agreement conflicts with it.')
) a(s, b), (values ('30000000-0000-0000-0000-000000000001'::uuid), ('30000000-0000-0000-0000-000000000002'::uuid)) x(d);

insert into app.notes (item_id, author_id, audience, body) values
  ('40000000-0000-0000-0000-000000000019', '20000000-0000-0000-0000-000000000002', 'counsel_only',
    'Litigation risk: this earnings claim has no written substantiation on file. Do not approve.'),
  ('40000000-0000-0000-0000-000000000019', '20000000-0000-0000-0000-000000000001', 'brand_and_counsel',
    'We took the average from our three company shops. Is that enough to say this?'),
  ('40000000-0000-0000-0000-000000000006', '20000000-0000-0000-0000-000000000002', 'brand_and_counsel',
    'Brand fund cap confirmed against the franchise agreement.');

update app.documents set status = 'published' where id = '30000000-0000-0000-0000-000000000002';

insert into app.deliveries (document_id, candidate_id) values
  ('30000000-0000-0000-0000-000000000002', '20000000-0000-0000-0000-000000000003'),
  ('30000000-0000-0000-0000-000000000002', '20000000-0000-0000-0000-000000000004');

insert into app.events (brand_id, actor_id, name, at) values
  ('10000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000001', 'signed_up', now() - interval '21 days'),
  ('10000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000001', 'first_draft_ready', now() - interval '20 days'),
  ('10000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000001', 'sent_to_counsel', now() - interval '18 days'),
  ('10000000-0000-0000-0000-000000000001', '20000000-0000-0000-0000-000000000002', 'first_item_approved', now() - interval '15 days'),
  ('10000000-0000-0000-0000-000000000002', '20000000-0000-0000-0000-000000000005', 'signed_up', now() - interval '9 days');
