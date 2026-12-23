-- Ordered funnel on session-level events. One session enters each stage at most once.
-- Ties are not considered proof of a later stage.
WITH views AS (
 SELECT session_key, min(ts) AS t_view FROM events WHERE event='view' GROUP BY 1
), carts AS (
 SELECT e.session_key, min(e.ts) AS t_cart FROM events e JOIN views v USING(session_key)
 WHERE e.event='cart' AND e.ts>v.t_view GROUP BY 1
), checkouts AS (
 SELECT e.session_key, min(e.ts) AS t_checkout FROM events e JOIN carts c USING(session_key)
 WHERE e.event='checkout' AND e.ts>c.t_cart GROUP BY 1
), purchase AS (
 SELECT e.session_key, min(e.ts) AS t_purchase FROM events e JOIN $previous p USING(session_key)
 WHERE e.event='purchase' AND e.ts>p.$time GROUP BY 1
)
SELECT s.session_key,s.user_id,s.device,s.source,s.started,
 v.t_view,c.t_cart,k.t_checkout,p.t_purchase
FROM sessions s LEFT JOIN views v USING(session_key) LEFT JOIN carts c USING(session_key)
LEFT JOIN checkouts k USING(session_key) LEFT JOIN purchase p USING(session_key)
