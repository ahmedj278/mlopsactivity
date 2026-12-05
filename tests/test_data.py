import pandas as pd
import pytest
from nvda.data import validate_bars, make_supervised, DataValidationError

def sample(n=45):
    rows=[]; close=100.0
    for i in range(n):
        op=close; close=close*(1+(0.002 if i%3 else -0.001)); rows.append({"date":(pd.Timestamp("2024-01-01")+pd.offsets.BDay(i)).strftime("%Y-%m-%d"),"open":op,"high":max(op,close)*1.01,"low":min(op,close)*.99,"close":close,"volume":100000+i*100})
    return pd.DataFrame(rows)

def test_validation_accepts_valid_bars(): assert len(validate_bars(sample()))==45

def test_duplicate_dates_rejected():
    x=sample(); x.loc[1,"date"]=x.loc[0,"date"]
    with pytest.raises(DataValidationError): validate_bars(x)

def test_bad_ohlc_rejected():
    x=sample(); x.loc[0,"high"]=1
    with pytest.raises(DataValidationError): validate_bars(x)

def test_label_uses_next_close_and_drops_final_row():
    x=sample(); X,y,rows=make_supervised(x)
    assert rows.date.iloc[-1] != x.date.iloc[-1]
    assert set(y.unique()).issubset({0,1})
