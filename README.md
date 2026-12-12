# Log Continuity

[![Python checks](https://github.com/VinayK88/Log-Continuity/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/VinayK88/Log-Continuity/actions/workflows/tests.yml) &nbsp; **Python 3.11+** · Offline CLI · Optional FastAPI service

Find gaps in security telemetry, distinguish open outages from recovered feeds and test how long to wait before alerting.

[Quick start](#quick-start) · [Dashboard](#interactive-dashboard) · [Benchmark](#synthetic-benchmark) · [Your data](#use-your-own-data) · [API + ML](#api-and-forecasting) · [Reference](#technical-reference)

![Identity missed four scheduled receipts, cloud audit missed two and resumed, and VPN was on time.](case-map.svg)

**Check the identity collector first.** The last receipt arrived at 11:40 UTC. Cloud audit resumed at 11:50, but two receipts are missing. Reconcile upstream and indexed counts before closing that gap.

*Fictional airline case · December 1, 2026 at 12:00 UTC* &nbsp; [Input](case.csv) · [Policy](case.json) · [Evidence](case-result.json)

## Quick start

```sh
git clone https://github.com/VinayK88/Log-Continuity.git
cd Log-Continuity
python3 case_study.py --html > case-report.html
python3 studio.py > dashboard.html
```

Open `case-report.html` to inspect the case above or `dashboard.html` to explore a larger synthetic dataset.

**Prefer a ready-made demo?** Open a [successful workflow run](https://github.com/VinayK88/Log-Continuity/actions/workflows/tests.yml), download `Log-Continuity-demo` from **Artifacts** and unzip it. The archive also includes the benchmark report and JSON evidence.

## Interactive dashboard

Change **Late arrival grace** from 2 to 5 minutes. Across eight feeds, reported silence falls from **929 to 680 source-minutes**. The extra tolerance postpones alerts. It cannot recover missing events.

[![Silence by source · 24 hours and sensitivity across five settings. Synthetic dashboard preview.](scenario.svg)](scenario.svg)

Choose a setting, filter the queue and select **Inspect** to see the evidence. **Export filtered JSON** includes matches from every page. The charts always show the full scenario.

<details>
<summary>How to read the chart and reproduce the dashboard</summary>

The heatmap groups silent time into hourly buckets over the trailing day. Silence starts after cadence plus grace and stops at the next receipt or cutoff. Coverage starts at the later of the first receipt and the window start. Simultaneous silence on two sources adds two source-minutes per minute.

```sh
python3 studio.py --format csv > demo.csv
python3 studio.py demo.csv --as-of 2026-12-01T12:00:00Z > replay.html
python3 studio.py --format json > scenarios.json
python3 figure.py > scenario.svg
```

[Scenario model](studio.py) · [Dashboard template](template.html) · [Visual generator](figure.py) · [Scenario tests](test_studio.py)

</details>

## Synthetic benchmark

### Does tuning each feed improve detection?

| Policy | Outages caught | False alerts | F1 |
| --- | ---: | ---: | ---: |
| Fixed 120-second grace | 174 / 215 | 286 | 0.516 |
| Per-feed 99th percentile | 201 / 215 | 309 | 0.554 |

The calibrated policy catches **27 more outages** at the cost of **23 more false alerts**. Compare that workload with the cost of missing an outage before changing thresholds.

[Results](metrics.json) · [Algorithm](analysis_engine.py) · [Tests](test_benchmark.py)

<details>
<summary>Method, assumptions and reproduction steps</summary>

Each of eight feeds has 800 labeled intervals. The first 400 set the 99th percentile of delay beyond cadence. The next 400 test the frozen threshold, with 25% more background jitter halfway through evaluation. Each interval contributes at most one alert.

**Limits**  
Calibration assumes a clean history. The replay uses completed intervals and cannot measure an ongoing outage. To replace its inputs, supply a unique integer sequence per source, elapsed and cadence seconds, and a Boolean outage label.

```sh
python3 benchmark.py --format input > experiment.json
python3 benchmark.py experiment.json > evidence.json
python3 benchmark.py experiment.json --format html > evaluation.html
```

Edit `experiment.json` to change the data or assumptions, then rerun the last two commands. Open `evaluation.html` to filter the evidence.

</details>

## API and forecasting

[![Service verification](https://github.com/VinayK88/Log-Continuity/actions/workflows/service.yml/badge.svg?branch=main)](https://github.com/VinayK88/Log-Continuity/actions/workflows/service.yml) · [Run with Docker](OPERATIONS.md) · [Example request](example.json) · [Model card](MODEL.md)

**Will the next hour include a missed heartbeat?** The optional forecasting experiment ranks cases for review. The operational analysis still uses the explicit rules and assumptions described above.

| Synthetic time split | Result |
| --- | ---: |
| Training rows available before cutoff | 479 |
| Held-out records | 120 |
| Constant baseline Brier score | 0.2543 |
| Logistic model Brier score | 0.1790 |
| Positive outcomes among the top 24 | 21 |

Lower Brier scores indicate smaller squared probability errors. The simulation generates outcomes from the input features. These results test the evaluation pipeline and cannot establish performance on real records.

The local service accepts **Splunk search results for scheduled collector heartbeats** in a prepared JSON format. It returns the case evidence and keeps aggregate history in PostgreSQL or SQLite. It requires no access to a live vendor account.

## Use your own data

Export scheduled health events from the monitored delivery path. Include a source name, a positive integer cadence in minutes and a receipt timestamp. Deduplication occurs per source and timestamp. A source that never appears cannot be evaluated.

```csv
source,cadence_minutes,heartbeat
```

Match [case.csv](case.csv) and adapt [case.json](case.json) to your export. Set `as_of` to the snapshot time. Include a UTC offset or `Z` on every timestamp.

```sh
python3 case_study.py --csv /path/to/export.csv --policy /path/to/policy.json > result.json
```

> [!IMPORTANT]
> Keep real exports and generated reports outside public repositories. HTML reports contain the underlying evidence even when rows are hidden. These tools work on local files and do not change live systems.

## Technical reference

<details>
<summary>Single-snapshot CLI, sample output and exit codes</summary>

The [small sample](sample.csv) is separate from the airline case and the larger dashboard.

![Snapshot report for Log Continuity](preview.svg)

**identity** missed two slots before a receipt at 11:30 UTC and another three by noon. Check the current gap first, then confirm that the recovered interval was backfilled. The repeated 11:30 receipt adds no coverage.

| Identity · UTC | 11:00 | 11:10 | 11:20 | 11:30 | 11:40 | 11:50 | 12:00 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Receipt | Yes | Miss | Miss | Twice | Miss | Miss | Miss |
| Gap | | Closed | Closed | | Open | Open | Open |

The cutoff is inclusive for an outstanding heartbeat. A receipt exactly on time fills its slot.

The snapshot and case count missed slots with no grace. An outstanding receipt due exactly at the cutoff counts as missing. Each receipt resets the clock. The receipt percentage can be inflated by retries.

```sh
python3 log_continuity.py --format html > report.html
python3 log_continuity.py --format svg > preview.svg
python3 log_continuity.py /path/to/export.csv --as-of 2026-12-01T12:00:00Z --fail-on-findings > findings.json
```

Replace the example cutoff with your snapshot time. The chart shows up to eight groups. JSON includes the full analysis.

| Exit code | Meaning |
| ---: | --- |
| 0 | Completed successfully |
| 1 | Findings present with `--fail-on-findings` enabled |
| 2 | Invalid input or arguments |

[CLI source](log_continuity.py) · [Renderer](visuals.py) · [Report tests](test_reports.py)

</details>

<details>
<summary>Verify the case and run the test suite</summary>

```sh
python3 case_study.py | diff - case-result.json
python3 -m unittest discover -v
```

The [workflow](.github/workflows/tests.yml) runs unit tests on Python 3.11 and 3.13. A separate browser job uses Playwright to test the dashboard and package the demo. Playwright is only needed for browser testing.

[Case runner](case_study.py) · [Decision test](test_case.py) · [Benchmark runner](benchmark.py) · [Browser checks](browser_check.py)

</details>
