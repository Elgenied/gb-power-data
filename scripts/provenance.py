"""Record cached inputs without publishing absolute paths or implying fresh downloads."""
import hashlib
import json
import os
import platform
from datetime import datetime, timezone
from pathlib import Path
import importlib.metadata
import pandas as pd
from build_hourly import RAW, DATA

SOURCE = {
    "demand": "https://www.neso.energy/data-portal/historic-demand-data",
    "cost": "https://www.neso.energy/data-portal/daily-balancing-costs-balancing-services-use-system",
    "wind_forecast": "https://www.neso.energy/data-portal/day-ahead-wind-forecast",
    "wind": "https://www.neso.energy/data-portal/monthly-operational-metered-wind-output",
    "MID": "https://data.elexon.co.uk/bmrs/api/v1/datasets/MID/stream",
    "NDF": "https://data.elexon.co.uk/bmrs/api/v1/datasets/NDF/stream",
    "FUELHH": "https://data.elexon.co.uk/bmrs/api/v1/datasets/FUELHH/stream",
}

def manifest():
    rows = []
    for pattern in ["demand20*.csv", "cost20*.csv", "wind20*.csv", "wind_forecast.csv",
                    "MID_*.gz", "NDF_*.gz", "FUELHH_*.gz"]:
        for path in sorted(RAW.glob(pattern)):
            family = next(k for k in SOURCE if path.name.startswith(k))
            rows.append({"file": path.name, "bytes": path.stat().st_size,
                         "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                         "source": SOURCE[family],
                         "cache_content": "previous-day national forecasts only" if family=="NDF" else "source records"})
    table = pd.DataFrame(rows)
    table.to_csv(DATA / "source_manifest.csv", index=False)
    return table

if __name__ == "__main__":
    rows = manifest()
    root = DATA.parent
    rows.to_csv(root / "results/source_manifest.csv", index=False)
    info = {"recorded_utc": datetime.now(timezone.utc).isoformat(),
            "note": "Hashes of the cache used for this run; recorded time is not original retrieval time.",
            "python": platform.python_version(),
            "packages": {p: importlib.metadata.version(p) for p in [
                "numpy", "pandas", "statsmodels", "scipy", "matplotlib", "nbclient", "nbformat"]}}
    (root / "results/environment.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(f"Recorded {len(rows)} source files.")
