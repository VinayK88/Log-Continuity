"""Exercise the running Compose stack, including Postgres."""
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

url = "http://127.0.0.1:" + os.environ.get("REVIEW_PORT", "8112")
headers = {"X-API-Key": os.environ["REVIEW_KEY"], "Content-Type": "application/json"}
data = Path("example.json").read_bytes()
expected = json.loads(Path("case-result.json").read_text())
for _ in range(2):
    with urlopen(Request(url+"/v1/analyze", data=data, headers=headers), timeout=15) as r:
        result = json.load(r)
        assert result["metrics"] == expected["metrics"]
with urlopen(Request(url+"/v1/history", headers=headers), timeout=15) as r:
    assert sum(item["run_id"] == result["run_id"] for item in json.load(r)) == 1
with urlopen(url+"/demo", timeout=15) as r:
    assert b"Scenario explorer" in r.read()
