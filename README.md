# Log Continuity

Reconstruct missing heartbeat intervals for each security log source.

## Try it

Run inside this folder with Python 3.11 or newer. The default run uses [synthetic records](sample.csv) and a fixed cutoff of noon UTC on December 1, 2026.

```sh
python3 log_continuity.py
python3 -m unittest discover
python3 log_continuity.py sample.csv --as-of 2026-12-01T12:00:00Z
```

## Interpret the report

Use scheduled heartbeat records with positive integer cadences. Each receipt resets the schedule. An outstanding heartbeat due exactly at the cutoff counts as missing. There is no grace period. Check ingestion delays before escalating. Coverage starts at the first observed receipt and excludes entirely absent sources.

Use the exact CSV header shown below. All fields are required. Include an offset or Z on timestamps. Use a consistent snapshot at the cutoff.

```csv
source,cadence_minutes,heartbeat
```

Reports go to standard output. Add `--fail-on-findings` to return exit code 1 when the queue has entries. Invalid input returns 2. Keep real exports and reports outside the repository.

## Sample result

```json
{
  "sources": 3,
  "duplicates": 1,
  "findings": [
    {
      "source": "cloud",
      "after": "2026-12-01T11:45:00+00:00",
      "until": "2026-12-01T12:00:00+00:00",
      "ongoing": true,
      "missed_slots": 1
    },
    {
      "source": "identity",
      "after": "2026-12-01T11:00:00+00:00",
      "until": "2026-12-01T11:30:00+00:00",
      "ongoing": false,
      "missed_slots": 2
    },
    {
      "source": "identity",
      "after": "2026-12-01T11:30:00+00:00",
      "until": "2026-12-01T12:00:00+00:00",
      "ongoing": true,
      "missed_slots": 3
    }
  ]
}
```
