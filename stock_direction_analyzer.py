import os
import pandas as pd
import numpy as np
from ta.momentum import RSIIndicator
from ta.trend import MACD, SMAIndicator

try:
    from kiteconnect import KiteConnect
except Exception:
    KiteConnect = None

try:
    from bsedata.bse import BSE
except Exception:
    BSE = None


def normalize_symbol(symbol):
    s = symbol.upper().strip()
    if ':' in s:
        ex, sym = s.split(':', 1)
        return ex, sym
    return 'NSE', s


def get_kite_client():
    api_key = os.getenv('KITE_API_KEY')
    access_token = os.getenv('KITE_ACCESS_TOKEN')
    if not KiteConnect or not api_key or not access_token:
        return None
    kite = KiteConnect(api_key=api_key)
    kite.set_access_token(access_token)
    return kite


def _score(close, volume):
    close = pd.Series(close).dropna().astype(float)
    volume = pd.Series(volume)
    if len(close) < 30:
        return {'error': 'Not enough data'}
    sma20 = SMAIndicator(close, window=20).sma_indicator().iloc[-1]
    sma50 = SMAIndicator(close, window=50).sma_indicator().iloc[-1] if len(close) >= 50 else np.nan
    sma200 = SMAIndicator(close, window=200).sma_indicator().iloc[-1] if len(close) >= 200 else np.nan
    rsi = RSIIndicator(close, window=14).rsi().iloc[-1]
    macd_hist = MACD(close).macd_diff().iloc[-1]
    last = float(close.iloc[-1])
    short = 0
    short += 15 if (not np.isnan(sma50) and last > sma20 > sma50) or (np.isnan(sma50) and last > sma20) else 5
    short += 10 if len(volume) and volume.iloc[-1] > volume.tail(min(20, len(volume))).mean() else 5
    short += 10 if 45 <= rsi <= 70 else (5 if rsi > 70 else 3)
    short += 10 if macd_hist > 0 else 3
    short += 5
    long = 0
    long += 10 if (not np.isnan(sma200) and last > sma200) else 5
    long += 10 if close.iloc[-1] > close.iloc[0] else 3
    long += 10 if close.pct_change().tail(min(60, len(close)-1)).mean() > 0 else 5
    long += 10
    long += 10
    short_bias = 'Bullish' if short >= 40 else ('Neutral' if short >= 25 else 'Bearish')
    long_bias = 'Bullish' if long >= 40 else ('Neutral' if long >= 25 else 'Bearish')
    rec = 'Buy / Accumulate' if short_bias == 'Bullish' and long_bias == 'Bullish' else ('Buy on dips' if short_bias != 'Bearish' and long_bias == 'Bullish' else ('Trade only' if short_bias == 'Bullish' and long_bias != 'Bearish' else 'Avoid'))
    return {'last_price': last, 'sma20': float(sma20), 'sma50': None if pd.isna(sma50) else float(sma50), 'sma200': None if pd.isna(sma200) else float(sma200), 'rsi': float(rsi), 'macd_hist': float(macd_hist), 'short_score': int(short), 'long_score': int(long), 'short_bias': short_bias, 'long_bias': long_bias, 'confidence': int(round((short + long) / 20)), 'support': float(round(close.rolling(20).min().iloc[-1], 2)), 'resistance': float(round(close.rolling(20).max().iloc[-1], 2)), 'recommendation': rec}


def kite_symbol(exch, sym):
    exch = exch.upper()
    if exch == 'NSE':
        return f'NSE:{sym}'
    if exch == 'BSE':
        return f'BSE:{sym}'
    return f'{exch}:{sym}'


def analyze_stock(symbol):
    exch, sym = normalize_symbol(symbol)
    kite = get_kite_client()
    if kite is not None:
        try:
            q = kite.quote([kite_symbol(exch, sym)])
            first = next(iter(q.values()))
            token = first.get('instrument_token')
            if token:
                hist = kite.historical_data(token, from_date='2025-01-01', to_date='2026-05-26', interval='day')
                if hist:
                    df = pd.DataFrame(hist)
                    out = _score(df['close'], df.get('volume', pd.Series(index=df.index)))
                    out['source'] = 'Kite'
                    out['symbol'] = kite_symbol(exch, sym)
                    return out
        except Exception as e:
            kite_error = str(e)
        else:
            kite_error = 'Kite data not available'
    else:
        kite_error = 'Kite not configured'

    if BSE is not None and exch == 'BSE':
        try:
            b = BSE(update_codes=True)
            q = b.getQuote(sym)
            if q:
                return {'source': 'BSE', 'symbol': sym, 'last_price': q.get('currentValue') or q.get('ltp') or q.get('last_price'), 'error': None}
        except Exception as e:
            return {'error': f'BSE failed: {e} / Kite: {kite_error}'}

    return {'error': f'No data found. Kite: {kite_error}'}
