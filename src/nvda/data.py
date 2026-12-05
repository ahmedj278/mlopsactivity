from __future__ import annotations
import hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd

REQUIRED = ["date", "open", "high", "low", "close", "volume"]
FEATURES = ["ret_1", "ret_2", "ret_5", "range_pct", "body_pct", "volatility_5", "volume_change", "volume_z20"]

class DataValidationError(ValueError):
    pass

def canonical_hash(bars: list[dict]) -> str:
    raw = json.dumps(bars, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

def validate_bars(frame: pd.DataFrame, *, require_unique: bool = True) -> pd.DataFrame:
    missing = set(REQUIRED) - set(frame.columns)
    if missing:
        raise DataValidationError(f"Missing columns: {sorted(missing)}")
    df = frame[REQUIRED].copy()
    df["date"] = pd.to_datetime(df.date, errors="coerce").dt.strftime("%Y-%m-%d")
    if df.date.isna().any(): raise DataValidationError("Invalid date")
    for c in REQUIRED[1:]: df[c] = pd.to_numeric(df[c], errors="coerce")
    if not np.isfinite(df[REQUIRED[1:]].to_numpy(dtype=float)).all(): raise DataValidationError("Non-finite or non-numeric OHLCV")
    if (df[["open", "high", "low", "close"]] <= 0).any().any(): raise DataValidationError("Prices must be positive")
    if (df.volume < 0).any() or (df.volume % 1 != 0).any(): raise DataValidationError("Volume must be a nonnegative integer")
    if (df.high < df[["open", "close", "low"]].max(axis=1)).any(): raise DataValidationError("High violates OHLC bounds")
    if (df.low > df[["open", "close", "high"]].min(axis=1)).any(): raise DataValidationError("Low violates OHLC bounds")
    if require_unique and df.date.duplicated().any(): raise DataValidationError("Duplicate trading date")
    if not df.date.is_monotonic_increasing: raise DataValidationError("Dates must be chronological")
    return df

def make_supervised(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """Features at t predict close(t+1)>close(t); final row is deliberately unlabeled."""
    df = validate_bars(frame)
    close = df.close.astype(float); volume = df.volume.astype(float)
    x = pd.DataFrame(index=df.index)
    x["ret_1"] = close.pct_change(1)
    x["ret_2"] = close.pct_change(2)
    x["ret_5"] = close.pct_change(5)
    x["range_pct"] = (df.high - df.low) / close
    x["body_pct"] = (df.close - df.open) / df.open
    x["volatility_5"] = close.pct_change().rolling(5).std()
    x["volume_change"] = volume.pct_change().replace([np.inf, -np.inf], np.nan)
    roll_mean = volume.rolling(20).mean(); roll_std = volume.rolling(20).std()
    x["volume_z20"] = (volume - roll_mean) / roll_std.replace(0, np.nan)
    next_close = close.shift(-1)
    y = (next_close > close).astype("int8")
    valid = x.notna().all(axis=1) & next_close.notna()
    return x.loc[valid].astype(float), y.loc[valid], df.loc[valid].copy()

def load_csv(path: str | Path) -> pd.DataFrame:
    return validate_bars(pd.read_csv(path))
