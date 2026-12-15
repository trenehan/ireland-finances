"""CSO PxStat fetcher: downloads JSON-stat 2.0 datasets, caches raw, flattens to DataFrames."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

BASE = "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/{code}/JSON-stat/2.0/en"
ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "cso"


def fetch_raw(code: str, refresh: bool = False) -> dict:
    """Download a dataset (or read the cached copy). Raw JSON is kept for traceability."""
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / f"{code}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    resp = requests.get(BASE.format(code=code), timeout=120)
    resp.raise_for_status()
    data = resp.json()
    if data.get("class") != "dataset":
        raise ValueError(f"{code}: unexpected response {str(data)[:200]}")
    data["_retrieved"] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def to_frame(ds: dict) -> pd.DataFrame:
    """Flatten a JSON-stat 2.0 dataset into a long DataFrame (one column per dimension + value)."""
    ids = ds["id"]
    sizes = ds["size"]
    labels = {}
    for d in ids:
        cat = ds["dimension"][d]["category"]
        idx = cat["index"]
        order = idx if isinstance(idx, list) else sorted(idx, key=idx.get)
        labels[d] = [cat["label"].get(k, k) for k in order]
    names = [ds["dimension"][d].get("label", d) for d in ids]

    import itertools

    combos = list(itertools.product(*[range(s) for s in sizes]))
    values = ds["value"]
    if isinstance(values, dict):
        values = [values.get(str(i)) for i in range(len(combos))]
    rows = [
        [labels[d][i] for d, i in zip(ids, combo)] + [v]
        for combo, v in zip(combos, values)
    ]
    df = pd.DataFrame(rows, columns=names + ["value"])
    return df


def load(code: str, refresh: bool = False) -> pd.DataFrame:
    ds = fetch_raw(code, refresh)
    df = to_frame(ds)
    df.attrs.update(
        code=code,
        title=ds.get("label"),
        source=ds.get("source"),
        updated=ds.get("updated"),
        retrieved=ds.get("_retrieved"),
        unit={k: v for k, v in ds.get("extension", {}).items() if k in ("subject", "product")},
    )
    return df
