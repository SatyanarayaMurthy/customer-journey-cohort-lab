-- Run in a BigQuery project with the BigQuery API enabled. Export results as CSV.
-- No billing credentials or cloud access are required by the local runner.
SELECT
  TIMESTAMP_MICROS(event_timestamp) AS timestamp,
  user_pseudo_id AS user_id,
  event_name,
  COALESCE(device.category,'unknown') AS device,
  COALESCE(traffic_source.source,'unknown') AS source,
  COALESCE((SELECT CAST(value.int_value AS STRING) FROM UNNEST(event_params) WHERE key='ga_session_id' LIMIT 1),'') AS session_id
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
AND user_pseudo_id IS NOT NULL
AND event_name IN ('session_start','page_view','view_item','add_to_cart','begin_checkout','purchase')
