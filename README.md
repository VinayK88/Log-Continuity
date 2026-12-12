# Log Continuity

Reconstruct missing heartbeat intervals for each security log source.

![Missed slots by source. Synthetic data from the included CSV.](preview.svg)

**Telemetry reliability** · Python 3.11+ · Standard library · Offline

## What the sample reveals

**identity** missed two slots before a receipt at 11:30 UTC and another three by noon. Check the current gap first, then confirm that the recovered interval was backfilled. The repeated 11:30 receipt adds no coverage.

| Identity · UTC | 11:00 | 11:10 | 11:20 | 11:30 | 11:40 | 11:50 | 12:00 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Receipt | Yes | Miss | Miss | Twice | Miss | Miss | Miss |
| Gap | | Closed | Closed | | Open | Open | Open |

The cutoff is inclusive for an outstanding heartbeat. A receipt exactly on time fills its slot.

## Run it locally

```sh
git clone https://github.com/VinayK88/Log-Continuity.git
cd Log-Continuity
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

## Reproduce the visual

```sh
python3 -m unittest discover -v
python3 log_continuity.py --format svg > preview.svg
```

The [analysis code](log_continuity.py) computes the metrics used by the [renderer](visuals.py). The [report tests](test_reports.py) compare the checked-in chart with fresh output, check threshold behavior and verify that input labels are escaped. The chart displays up to eight groups. JSON includes the complete analysis.
