CREATE OR REPLACE VIEW v_request AS
WITH priced AS (
  SELECT r.*, p.name AS product_name, p.family, p.list_price, p.unit_cost,
         d.rep_limit_pct, d.manager_limit_pct, d.floor_margin_pct,
         ROUND(p.list_price * (1 - r.discount_pct / 100), 2) AS net_price
  FROM price_request r
  JOIN product p ON p.sku = r.sku
  JOIN discount_policy d ON d.family = p.family
), measured AS (
  SELECT priced.*,
         ROUND(net_price * quantity, 2) AS net_value,
         ROUND((list_price - net_price) * quantity, 2) AS discount_value,
         ROUND(100 * (net_price - unit_cost) / NULLIF(net_price, 0), 1) AS margin_pct
  FROM priced
)
SELECT measured.*,
  CASE
    WHEN margin_pct IS NULL OR margin_pct < floor_margin_pct OR discount_pct > manager_limit_pct THEN 'director'
    WHEN discount_pct > rep_limit_pct THEN 'manager'
    ELSE 'rep'
  END AS required_role
FROM measured;

-- One row per (user, request the user may see). The request list and the decision read this view.
CREATE OR REPLACE VIEW v_request_access AS
SELECT u.username, u.role AS viewer_role, v.*,
  CASE
    WHEN v.status <> 'open' THEN 'This request is already decided.'
    WHEN v.required_role = 'director' AND u.role <> 'director' THEN 'Needs a director.'
    WHEN v.required_role = 'manager' AND u.role = 'rep' THEN 'Needs a sales manager or a director.'
    WHEN v.required_role <> 'rep' AND v.raised_by = u.username THEN 'You raised it, so someone else decides.'
    ELSE ''
  END AS blocked_reason
FROM app_user u
JOIN v_request v ON u.region IS NULL OR u.region = v.region;
