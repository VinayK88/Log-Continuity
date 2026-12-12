# Log Continuity

Reconstruct blind intervals and measure the effect of ingestion tolerance.

![Silence by source · 24 hours and sensitivity across five settings](scenario.svg)

[Dashboard build and tests](https://github.com/VinayK88/Log-Continuity/actions/workflows/tests.yml) · [Analysis](studio.py) · [Scenario tests](test_studio.py) · [CSV format](sample.csv)

## Field example · Missing identity telemetry

The SOC sees fewer sign-in alerts before a busy departure period. Did monitoring go quiet or did the identity feed stop arriving?

At noon, **Identity** has missed four five-minute slots since 11:40 UTC. Cloud-audit missed two slots but resumed at 11:50. VPN remained on schedule. The count uses strict deadlines without the scenario dashboard’s two-minute grace.

**Operational decision**  
The on-call engineer checks the Identity collector and ingestion queue first. Compare upstream and indexed record counts across both gaps. Close only after fresh receipts and a backfill reconciliation, documenting any missing records. A resumed heartbeat alone cannot establish completeness.

**Try the fictional airline case**

```sh
python3 case_study.py --html > case-report.html
```

[Input CSV](case.csv) · [Policy and cutoff](case.json) · [Expected evidence](case-result.json) · [Decision test](test_case.py)

<details>
<summary>Using an operational export</summary>

Export scheduled health events from the SIEM. Map the collector name, expected heartbeat cadence and UTC receipt time. Use health events from the same delivery path as the monitored logs. Do not treat irregular business activity as a heartbeat.

Match the example headers and update the policy cutoff to the export time. Keep sensitive files outside this repository. Run locally with Python 3.11 or later.

```sh
python3 case_study.py --csv /path/to/export.csv --policy /path/to/policy.json > /path/to/result.json
```

The sample snapshot is December 1, 2026 at 12:00 UTC. This is a read-only exercise with fictional records. The script does not connect to enterprise systems or apply changes.

</details>

## Chronological outage replay

Per-source calibration caught **201 of 215 outages** versus **174** with a fixed threshold. False alerts rose from **286 to 309**. F1 increased from **0.516 to 0.554**.

**Synthetic benchmark** · [Methods](analysis_engine.py) · [Results](metrics.json) · [Verification](test_benchmark.py)

Each of eight feeds contributes 800 intervals. Fit the 99th percentile of excess delay on the first 400 intervals per feed. Freeze it for the next 400, including a 25% increase in background jitter halfway through evaluation. The baseline adds 120 seconds to the cadence. One interval contributes at most one alert. The evidence includes source-level counts and time since the last receipt.

This benchmark uses labeled, completed intervals rather than a live stream. Use a unique integer sequence per source, elapsed seconds and a Boolean outage label. The synthetic calibration period is clean. Real history may contain outages.

<details>
<summary>Reproduce the comparison or test a different scenario</summary>

Run from the repository root with Python 3.11 or newer.

```sh
python3 benchmark.py --format input > experiment.json
python3 benchmark.py experiment.json > evidence.json
python3 benchmark.py experiment.json --format html > evaluation.html
python3 -m unittest discover -v
```

Edit the generated JSON to change assumptions or replace the example records. Open **evaluation.html** to filter the underlying evidence. The GitHub Actions demo archive includes both this report and the original interactive dashboard. Only synthetic inputs belong in public artifacts.

</details>

## How much silence disappears under a more tolerant policy?

Across eight feeds, increasing grace from 2 to 5 minutes changes measured silence from **929 to 680 source-minutes**. The difference is time the policy tolerates. No additional data arrived.

These results come from a seeded synthetic dataset as of December 1, 2026 at noon UTC. The model runs locally with Python 3.11+ and the standard library.

## Explore the scenarios

```sh
git clone https://github.com/VinayK88/Log-Continuity.git
cd Log-Continuity
python3 studio.py > dashboard.html
```

Open **dashboard.html** in a browser. Select a setting under **Late arrival grace**, filter the table by status, then select **Inspect** for the evidence. Export filtered JSON includes all matching pages. The chart and headline numbers always describe the full scenario.

You can also download **Log-Continuity-demo** from a successful GitHub Actions run while the artifact is available. Extract the archive before opening the dashboard.

### Method and assumptions

Sort unique receipts by source. Silence starts after cadence plus grace and ends at the next receipt or cutoff. Clip intervals to the trailing day, then split them across 24 hourly buckets. Coverage uses observed time since the later of the first receipt and window start. A feed with zero exposure gets no percentage. Unlike the small CLI example below, this measures elapsed silence instead of missed slots.

Top eight sources by silence. Gray means no observation. Shared hours suggest a common issue but do not prove simultaneous outages.

### Reproduce or replace the dataset

```sh
python3 studio.py --format csv > demo.csv
python3 studio.py demo.csv --as-of 2026-12-01T12:00:00Z > replay.html
python3 studio.py --format json > scenarios.json
python3 figure.py > scenario.svg
python3 -m unittest discover -v
```

For a local export, substitute its filename and actual cutoff. The dashboard embeds evidence for all five settings, even when filters hide rows. Keep real reports private. For large inputs, start with a bounded cohort because the browser loads all scenarios into memory.

---

## Single-snapshot CLI

The smaller [sample.csv](sample.csv) below is a separate worked example for checking individual decisions by hand.

![Missed slots by source. Synthetic data from the included CSV.](preview.svg)

**Telemetry reliability** · Python 3.11+ · Standard library · Offline

## What the sample reveals

**identity** missed two slots before a receipt at 11:30 UTC and another three by noon. Check the current gap first, then confirm that the recovered interval was backfilled. The repeated 11:30 receipt adds no coverage.

| Identity · UTC | 11:00 | 11:10 | 11:20 | 11:30 | 11:40 | 11:50 | 12:00 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Receipt | Yes | Miss | Miss | Twice | Miss | Miss | Miss |
| Gap | | Closed | Closed | | Open | Open | Open |

The cutoff is inclusive for an outstanding heartbeat. A receipt exactly on time fills its slot.

### Run the snapshot report

```sh
python3 log_continuity.py --format html > report.html
```

Open `report.html` locally. Search the queue by source, decision or evidence, expand individual findings and open **Full summary** for the underlying metrics. Filtering leaves the chart unchanged so you can compare a subset with the full snapshot.

## How to read the numbers

Normalize offsets, deduplicate receipts and sort per source. The receipt percentage divides unique receipts by receipts plus inferred missed slots. It describes observed cadence, not uptime. Fast retries can inflate it. The chart shows each source’s share of missed slots.

Use scheduled heartbeat records with positive integer cadences. Each receipt resets the schedule. An outstanding heartbeat due exactly at the cutoff counts as missing. There is no grace period. Check ingestion delays before escalating. Coverage starts at the first observed receipt and excludes entirely absent sources.

## Analyze your own export

Match the header in [sample.csv](sample.csv). Every field is required. Use timestamps with UTC offsets or Z and set the cutoff to the time of your export.

```csv
source,cadence_minutes,heartbeat
```

```sh
python3 log_continuity.py /path/to/export.csv --as-of 2026-12-01T12:00:00Z --fail-on-findings > findings.json
```

| Exit | Meaning |
| --- | --- |
| 0 | Completed successfully |
| 1 | Review items found with `--fail-on-findings` enabled |
| 2 | Invalid input or arguments |

Keep real exports and reports private. HTML contains the evidence even when a row is filtered out. The tool only reads supplied records. Verify findings with the responsible team before acting.

### Reproduce the snapshot visual

```sh
python3 -m unittest discover -v
python3 log_continuity.py --format svg > preview.svg
```

The [analysis code](log_continuity.py) computes the metrics used by the [renderer](visuals.py). The [report tests](test_reports.py) compare the checked-in chart with fresh output, check threshold behavior and verify that input labels are escaped. The chart displays up to eight groups. JSON includes the complete analysis.
