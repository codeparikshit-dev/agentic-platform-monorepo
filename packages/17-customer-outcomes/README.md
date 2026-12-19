# Customer Automation Outcomes Study

This is a measurement pipeline and **synthetic case-study template**, not a claim about Anjali World Tourism results. `generate_fixture.py` deterministically writes 600 fictional leads plus five exact duplicate rows. `measure.py` validates the event contract, removes exact duplicates, excludes rows without consent, rejects conflicting lead IDs, and reports response p50/p95, qualified/booked/opt-out rates and handling hours per 100 eligible leads. It standardizes booking rates to the baseline channel mix and computes a seeded 1,000-resample bootstrap interval for the percentage-point difference.

```sh
python3 packages/17-customer-outcomes/generate_fixture.py
python3 packages/17-customer-outcomes/measure.py
```

The [report](../../artifacts/customer-outcomes-synthetic.json) is explicitly labeled synthetic. Infrastructure cost and revenue impact are `null`; paid API spend in this script is `$0`. A real case study requires approved anonymized event data, a defined observation window, outcome attribution, and preferably a contemporaneous control cohort. Before/after differences here are observational and cannot establish causation. Do not put the synthetic uplift on a CV as a client outcome.
