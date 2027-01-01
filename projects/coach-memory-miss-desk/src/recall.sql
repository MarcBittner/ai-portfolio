-- $1 cases: [{id, member, asked, message, topics, forced}], $2 kinds written down, $3 update rule, $4 days to half weight (0 = never)
WITH q AS (
  SELECT c.*, tsvector_to_array(to_tsvector('english', c.message)) AS asked_words
  FROM jsonb_to_recordset($1::jsonb) AS c(id text, member text, asked date, message text, topics text[], forced text[])
),
heard AS (
  SELECT q.id AS case_id, q.asked, q.topics, q.asked_words, l.*,
         coalesce(l.kind = ANY ($2::text[]), false) OR (l.kind IS NOT NULL AND l.id = ANY (q.forced)) AS kept
  FROM q JOIN line l ON l.member = q.member AND l.speaker = 'member' AND l.said_on < q.asked
),
scored AS (
  SELECT h.*,
         ARRAY(SELECT unnest(tsvector_to_array(h.words)) INTERSECT SELECT unnest(h.asked_words) ORDER BY 1) AS matched,
         h.topic = ANY (h.topics) AS same_topic
  FROM heard h
)
SELECT s.case_id, s.id, s.text, to_char(s.said_on, 'YYYY-MM-DD') AS said_on, s.seq, s.kind, s.topic, s.changes, s.tokens, s.kept,
       closer.id AS closed_by, lim.id AS limited_by,
       s.matched, cardinality(s.asked_words) AS words, coalesce(s.same_topic, false) AS same_topic,
       round((
         (cardinality(s.matched)::numeric / greatest(cardinality(s.asked_words), 1)
          + CASE WHEN s.same_topic THEN 0.5 ELSE 0 END
          + CASE WHEN s.kind IN ('goal', 'promise') THEN 0.1 ELSE 0 END)
         * CASE WHEN $4::int > 0 THEN power(0.5, (s.asked - s.said_on)::numeric / $4::int) ELSE 1 END
       ), 3)::float8 AS score
FROM scored s
LEFT JOIN LATERAL (
  SELECT n.id FROM scored n
  WHERE n.case_id = s.case_id AND n.topic = s.topic AND n.kept AND n.kind <> 'limit' AND s.kind <> 'limit'
    AND (n.said_on, n.seq) > (s.said_on, s.seq)
    AND CASE $3::text
          WHEN 'newest' THEN true
          -- A change closes facts and promises. A goal closes only for a newer goal, a health note never by itself.
          WHEN 'changed' THEN n.changes AND (s.kind IN ('fact', 'promise') OR (s.kind = 'goal' AND n.kind = 'goal'))
          ELSE false END
  ORDER BY n.said_on DESC, n.seq DESC LIMIT 1
) closer ON true
LEFT JOIN LATERAL (
  -- "Do not bring up X" holds for every note on X, until the member brings X up in the message.
  SELECT m.id FROM scored m
  WHERE m.case_id = s.case_id AND m.kind = 'limit' AND m.kept AND s.kind <> 'limit'
    AND m.topic = s.topic AND NOT m.topic = ANY (s.topics)
  ORDER BY m.said_on DESC, m.seq DESC LIMIT 1
) lim ON true
ORDER BY s.case_id, s.said_on, s.seq
