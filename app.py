"""
NDS Forex Signal Provider - Flask Application

A Smart Money Concepts (SMC) based forex signal provider with:
- Live chart with TradingView Lightweight Charts
- Real-time signal generation
- Multi-pair support with 16 currency pairs
- SMC analysis: Order Blocks, FVG, Supply/Demand, BOS/CHoCH, Liquidity Sweeps
"""

import json
from datetime import datetime, timezone

import numpy as np
from flask import Flask, jsonify, render_template, request
from flask.json.provider import DefaultJSONProvider

from data_provider import (
    PAIRS,
    TIMEFRAMES,
    generate_realistic_ohlcv,
    get_all_live_prices,
    get_live_price,
)
from smc_engine import generate_signals


class NumpyJSONProvider(DefaultJSONProvider):
    """Custom JSON provider that handles numpy types."""

    def default(self, o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.ndarray,)):
            return o.tolist()
        return super().default(o)


app = Flask(__name__)
app.json_provider_class = NumpyJSONProvider
app.json = NumpyJSONProvider(app)


@app.route("/")
def index():
    """Main dashboard page."""
    return render_template("index.html", pairs=PAIRS, timeframes=TIMEFRAMES)


@app.route("/api/candles")
def api_candles():
    """Get OHLCV candle data for a pair and timeframe."""
    pair = request.args.get("pair", "EUR/USD")
    timeframe = request.args.get("timeframe", "H1")
    bars = int(request.args.get("bars", 200))

    df = generate_realistic_ohlcv(pair, timeframe, bars)

    candles = []
    for ts, row in df.iterrows():
        candles.append({
            "time": int(ts.timestamp()),
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "close": row["close"],
            "volume": int(row["volume"]),
        })

    return jsonify({"pair": pair, "timeframe": timeframe, "candles": candles})


@app.route("/api/analysis")
def api_analysis():
    """Get full SMC analysis and signals for a pair."""
    pair = request.args.get("pair", "EUR/USD")
    timeframe = request.args.get("timeframe", "H1")

    df = generate_realistic_ohlcv(pair, timeframe, 200)
    analysis = generate_signals(df)

    # Convert numpy types to Python types for JSON serialization
    def convert(obj):
        if isinstance(obj, (float,)):
            return round(obj, 5)
        return obj

    # Add timestamps to candle-indexed items
    for key in ["order_blocks", "fair_value_gaps", "supply_demand_zones", "liquidity_sweeps"]:
        for item in analysis.get(key, []):
            idx = item.get("index", 0)
            if 0 <= idx < len(df):
                item["time"] = int(df.index[idx].timestamp())
            for k, v in item.items():
                if isinstance(v, float):
                    item[k] = round(v, 5)

    return jsonify({
        "pair": pair,
        "timeframe": timeframe,
        "analysis": analysis,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


@app.route("/api/prices")
def api_prices():
    """Get live prices for all pairs."""
    return jsonify({"prices": get_all_live_prices()})


@app.route("/api/price")
def api_price():
    """Get live price for a single pair."""
    pair = request.args.get("pair", "EUR/USD")
    return jsonify(get_live_price(pair))


@app.route("/api/signals/all")
def api_signals_all():
    """Get signals for all pairs on a specific timeframe."""
    timeframe = request.args.get("timeframe", "H1")
    signals = []

    for pair in PAIRS:
        df = generate_realistic_ohlcv(pair, timeframe, 200)
        analysis = generate_signals(df)
        sig = analysis["signal"]
        sig["pair"] = pair
        sig["timeframe"] = timeframe
        signals.append(sig)

    # Sort by absolute score (strongest signals first)
    signals.sort(key=lambda x: abs(x["score"]), reverse=True)

    return jsonify({
        "signals": signals,
        "timeframe": timeframe,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
