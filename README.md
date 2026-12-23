# Customer Journey & Cohort Lab

A CPU-only product analytics pipeline for ordered conversion funnels, cohort retention, segmentation and statistically qualified experiment comparisons.

## Run
Python 3.12 recommended.
```bash
python -m pip install -r requirements.txt
python pipeline.py
python -m unittest discover -v
streamlit run app.py
```
The default demo contains four stages and device labels. Without a generated output directory, the dashboard displays the committed real-data aggregate snapshot.

## Real datasets
- [RetailRocket ecommerce events](https://www.kaggle.com/datasets/retailrocket/ecommerce-dataset): extract events.csv and run:
```bash
python pipeline.py --kind retailrocket --input /path/to/events.csv
```
- [GA4 public ecommerce sample](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset): run sql/ga4_export.sql in BigQuery and export its results as CSV, then run:
```bash
python pipeline.py --kind ga4 --input /path/to/ga4.csv
```
- Optional [Marketing A/B Testing](https://www.kaggle.com/datasets/faviovaz/marketing-ab-testing) CSV: add --experiment /path/to/marketing_AB.csv.

Real RetailRocket includes view, add-to-cart and transaction but no checkout, device or traffic-source labels. No missing funnel stages or segment values are invented. The GA4 query is supplied, but actual GA4 BigQuery execution requires account access and was not verified here. Raw data is not bundled.

## Method and actual findings
Normalize CSV → DuckDB sessionization → strict stage order → weekly first-observed cohorts → two-proportion inference → dashboard/evidence.
Session gaps over 30 minutes create new observed sessions. Each subsequent stage requires strictly later time within that session. Cohorts exclude the final incomplete week and flag the initial partial week. Retention is observed activity, not lifetime retention.

The actual run processed 2,756,101 events across 1,407,580 users and 1,761,675 sessions. 1,755,781 had a view, 36,675 subsequently added to cart, and 10,721 proceeded to purchase. The largest relative loss is view-to-cart: investigate product detail usability and price/availability, then design a randomized experiment.

Separate marketing data: ad conversion 2.55% (564,577 users) vs PSA 1.79% (23,524 users); absolute difference 0.769 percentage points, 95% interval 0.587–0.936 pp. The two-proportion test is not proof of causality without independently verified randomized assignment and experiment integrity. Device comparisons are observational.

## Verification
Five unit/integration tests cover ordered funnel, session gaps, cohort reconciliation, inference and Streamlit AppTest. Both deterministic CLI and the real 2.7-million-event run were executed locally. GitHub Actions runs the demo and tests. No raw visitor identifiers are published.
