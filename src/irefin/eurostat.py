"""Eurostat dissemination API fetcher (JSON-stat 2.0), cached under data/raw/eurostat."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd
import requests

from .cso import ROOT, to_frame

RAW = ROOT / "data" / "raw" / "eurostat"
BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{code}"


def load(code: str, params: dict, refresh: bool = False, tag: str | None = None) -> pd.DataFrame:
    """Fetch (or read cached) dataset. The cache is keyed by `code` (+ `tag`): use a tag when the same
    code is fetched with different filters (e.g. peers vs Ireland only), or the first fetch is reused."""
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / (f"{code}.json" if not tag else f"{code}__{tag}.json")
    if path.exists() and not refresh:
        ds = json.loads(path.read_text(encoding="utf-8"))
    else:
        q = {"format": "JSON", "lang": "en", **params}
        resp = requests.get(BASE.format(code=code), params=q, timeout=180)
        resp.raise_for_status()
        ds = resp.json()
        if ds.get("class") != "dataset":
            raise ValueError(f"{code}: unexpected response {str(ds)[:200]}")
        ds["_retrieved"] = datetime.now(timezone.utc).isoformat()
        path.write_text(json.dumps(ds), encoding="utf-8")
    df = to_frame(ds)
    df.attrs.update(code=code, title=ds.get("label"), updated=ds.get("updated"), retrieved=ds.get("_retrieved"))
    return df
