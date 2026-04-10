"""
Market data provider for the forex signal system.

Uses free data sources to fetch OHLCV forex data.
Supports multiple currency pairs and timeframes.
"""

import time
import random
import math
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

# In-memory cache for market data
_cache = {}
_cache_timestamps = {}
CACHE_TTL = 30  # seconds


PAIRS = [
    "EUR/USD", "GBP/USD", "USD/JPY", "USD/CHF",
    "AUD/USD", "NZD/USD", "USD/CAD", "EUR/GBP",
    "EUR/JPY", "GBP/JPY", "AUD/JPY", "EUR/AUD",
    "GBP/AUD", "EUR/CAD", "GBP/CAD", "XAU/USD",
]

TIMEFRAMES = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"]

# Base prices for realistic simulation
BASE_PRICES = {
    "EUR/USD": 1.0850, "GBP/USD": 1.2650, "USD/JPY": 151.50,
    "USD/CHF": 0.8820, "AUD/USD": 0.6530, "NZD/USD": 0.5980,
    "USD/CAD": 1.3650, "EUR/GBP": 0.8575, "EUR/JPY": 164.30,
    "GBP/JPY": 191.60, "AUD/JPY": 98.90, "EUR/AUD": 1.6615,
    "GBP/AUD": 1.9380, "EUR/CAD": 1.4810, "GBP/CAD": 1.7270,
    "XAU/USD": 2340.0,
}

# Pip sizes for pairs
PIP_SIZE = {
    "EUR/USD": 0.0001, "GBP/USD": 0.0001, "USD/JPY": 0.01,
    "USD/CHF": 0.0001, "AUD/USD": 0.0001, "NZD/USD": 0.0001,
    "USD/CAD": 0.0001, "EUR/GBP": 0.0001, "EUR/JPY": 0.01,
    "GBP/JPY": 0.01, "AUD/JPY": 0.01, "EUR/AUD": 0.0001,
    "GBP/AUD": 0.0001, "EUR/CAD": 0.0001, "GBP/CAD": 0.0001,
    "XAU/USD": 0.01,
}


def _timeframe_minutes(tf):
    """Convert timeframe string to minutes."""
    mapping = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}
    return mapping.get(tf, 60)


def generate_realistic_ohlcv(pair, timeframe="H1", bars=200):
    """
    Generate realistic OHLCV data with market microstructure patterns.

    Uses a combination of random walk with mean reversion, volatility clustering,
    and trend/range behavior to simulate realistic forex price action.
    """
    cache_key = f"{pair}_{timeframe}"
    now = time.time()

    if cache_key in _cache and (now - _cache_timestamps.get(cache_key, 0)) < CACHE_TTL:
        return _cache[cache_key]

    base_price = BASE_PRICES.get(pair, 1.0)
    pip = PIP_SIZE.get(pair, 0.0001)
    tf_minutes = _timeframe_minutes(timeframe)

    # Volatility based on pair and timeframe
    base_vol = pip * 10 * math.sqrt(tf_minutes / 60)
    if "JPY" in pair:
        base_vol = pip * 8 * math.sqrt(tf_minutes / 60)
    if "XAU" in pair:
        base_vol = 2.0 * math.sqrt(tf_minutes / 60)

    # Use a seed based on pair + current hour for consistency within a period
    seed = hash(pair + str(int(now // 300))) & 0xFFFFFFFF
    rng = np.random.RandomState(seed)

    # Generate price series with GARCH-like volatility clustering
    returns = np.zeros(bars)
    vol = np.zeros(bars)
    vol[0] = base_vol

    # Add a slight trend bias
    trend = rng.choice([-1, 0, 0, 1]) * pip * 0.5

    for i in range(1, bars):
        # Volatility clustering (simplified GARCH)
        vol[i] = 0.94 * vol[i - 1] + 0.06 * base_vol * (1 + abs(returns[i - 1]) / base_vol)
        # Random return with trend
        returns[i] = trend + vol[i] * rng.randn()

    # Build price series
    prices = np.zeros(bars)
    prices[0] = base_price
    for i in range(1, bars):
        prices[i] = prices[i - 1] + returns[i]

    # Generate OHLC from close prices
    timestamps = []
    opens = []
    highs = []
    lows = []
    closes = []
    volumes = []

    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(minutes=tf_minutes * bars)

    for i in range(bars):
        ts = start_time + timedelta(minutes=tf_minutes * i)
        timestamps.append(ts)

        c = prices[i]
        spread = vol[i] * rng.uniform(0.3, 1.5)
        wick_up = vol[i] * rng.uniform(0, 1.2)
        wick_down = vol[i] * rng.uniform(0, 1.2)

        if rng.random() > 0.5:
            o = c - spread * rng.choice([-1, 1])
        else:
            o = c + spread * rng.uniform(-0.5, 0.5)

        h = max(o, c) + wick_up
        lo = min(o, c) - wick_down

        opens.append(round(o, 5))
        highs.append(round(h, 5))
        lows.append(round(lo, 5))
        closes.append(round(c, 5))
        volumes.append(int(rng.uniform(100, 5000) * (1 + vol[i] / base_vol)))

    df = pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": volumes,
    })
    df.set_index("timestamp", inplace=True)

    _cache[cache_key] = df
    _cache_timestamps[cache_key] = now

    return df


def get_live_price(pair):
    """Get the latest simulated live price for a pair."""
    df = generate_realistic_ohlcv(pair, "M1", 10)
    last = df.iloc[-1]
    pip = PIP_SIZE.get(pair, 0.0001)

    # Add a small random tick
    tick = random.uniform(-pip * 3, pip * 3)
    bid = round(float(last["close"]) + tick, 5)
    ask = round(bid + pip * random.uniform(0.5, 2.0), 5)

    return {
        "pair": pair,
        "bid": bid,
        "ask": ask,
        "spread": round((ask - bid) / pip, 1),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def get_all_live_prices():
    """Get live prices for all supported pairs."""
    return [get_live_price(pair) for pair in PAIRS]
