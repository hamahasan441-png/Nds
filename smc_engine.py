"""
SMC (Smart Money Concepts) Strategy Engine for Forex Signal Generation.

Implements:
- Market Structure Analysis (BOS / CHoCH)
- Supply and Demand Zones
- Order Blocks (OB)
- Fair Value Gaps (FVG)
- Liquidity Sweep Detection
- Signal Generation (Buy / Sell / Neutral)
"""

import numpy as np
import pandas as pd


def detect_swing_points(df, left=3, right=3):
    """Detect swing highs and swing lows using a rolling window approach."""
    highs = df["high"].values
    lows = df["low"].values
    n = len(df)
    swing_highs = [False] * n
    swing_lows = [False] * n

    for i in range(left, n - right):
        is_high = True
        is_low = True
        for j in range(1, left + 1):
            if highs[i] <= highs[i - j]:
                is_high = False
            if lows[i] >= lows[i - j]:
                is_low = False
        for j in range(1, right + 1):
            if highs[i] <= highs[i + j]:
                is_high = False
            if lows[i] >= lows[i + j]:
                is_low = False
        swing_highs[i] = is_high
        swing_lows[i] = is_low

    df["swing_high"] = swing_highs
    df["swing_low"] = swing_lows
    return df


def detect_market_structure(df):
    """
    Detect Break of Structure (BOS) and Change of Character (CHoCH).

    BOS = price breaks a swing high/low in the direction of the trend (continuation)
    CHoCH = price breaks a swing high/low against the trend (reversal signal)
    """
    df = detect_swing_points(df)

    structure = []
    last_swing_high = None
    last_swing_low = None
    trend = "neutral"

    for i in range(len(df)):
        event = None

        if df["swing_high"].iloc[i]:
            last_swing_high = {"price": df["high"].iloc[i], "index": i}
        if df["swing_low"].iloc[i]:
            last_swing_low = {"price": df["low"].iloc[i], "index": i}

        # Check for Break of Structure
        if last_swing_high and df["close"].iloc[i] > last_swing_high["price"]:
            if trend == "bullish":
                event = {"type": "BOS", "direction": "bullish", "price": last_swing_high["price"]}
            else:
                event = {"type": "CHoCH", "direction": "bullish", "price": last_swing_high["price"]}
                trend = "bullish"
            last_swing_high = None

        if last_swing_low and df["close"].iloc[i] < last_swing_low["price"]:
            if trend == "bearish":
                event = {"type": "BOS", "direction": "bearish", "price": last_swing_low["price"]}
            else:
                event = {"type": "CHoCH", "direction": "bearish", "price": last_swing_low["price"]}
                trend = "bearish"
            last_swing_low = None

        structure.append(event)

    df["structure"] = structure
    df["trend"] = trend
    return df


def detect_order_blocks(df):
    """
    Detect Order Blocks (OB).

    Bullish OB: Last bearish candle before a strong bullish move.
    Bearish OB: Last bullish candle before a strong bearish move.
    """
    obs = []
    atr = (df["high"] - df["low"]).rolling(14).mean()

    for i in range(2, len(df)):
        move = abs(df["close"].iloc[i] - df["open"].iloc[i])
        threshold = atr.iloc[i] * 1.5 if not pd.isna(atr.iloc[i]) else 0

        if move > threshold:
            # Strong bullish candle - look back for bearish OB
            if df["close"].iloc[i] > df["open"].iloc[i]:
                for j in range(i - 1, max(i - 4, 0), -1):
                    if df["close"].iloc[j] < df["open"].iloc[j]:
                        obs.append({
                            "type": "bullish_ob",
                            "index": j,
                            "top": df["open"].iloc[j],
                            "bottom": df["close"].iloc[j],
                            "timestamp": str(df.index[j]) if hasattr(df.index[j], "isoformat") else str(df.index[j]),
                        })
                        break

            # Strong bearish candle - look back for bullish OB
            if df["close"].iloc[i] < df["open"].iloc[i]:
                for j in range(i - 1, max(i - 4, 0), -1):
                    if df["close"].iloc[j] > df["open"].iloc[j]:
                        obs.append({
                            "type": "bearish_ob",
                            "index": j,
                            "top": df["close"].iloc[j],
                            "bottom": df["open"].iloc[j],
                            "timestamp": str(df.index[j]) if hasattr(df.index[j], "isoformat") else str(df.index[j]),
                        })
                        break

    return obs


def detect_fair_value_gaps(df):
    """
    Detect Fair Value Gaps (FVG) - imbalances in price action.

    Bullish FVG: gap between candle[i-2] high and candle[i] low (upward)
    Bearish FVG: gap between candle[i-2] low and candle[i] high (downward)
    """
    fvgs = []

    for i in range(2, len(df)):
        # Bullish FVG
        if df["low"].iloc[i] > df["high"].iloc[i - 2]:
            fvgs.append({
                "type": "bullish_fvg",
                "index": i - 1,
                "top": df["low"].iloc[i],
                "bottom": df["high"].iloc[i - 2],
                "timestamp": str(df.index[i - 1]) if hasattr(df.index[i - 1], "isoformat") else str(df.index[i - 1]),
            })

        # Bearish FVG
        if df["high"].iloc[i] < df["low"].iloc[i - 2]:
            fvgs.append({
                "type": "bearish_fvg",
                "index": i - 1,
                "top": df["low"].iloc[i - 2],
                "bottom": df["high"].iloc[i],
                "timestamp": str(df.index[i - 1]) if hasattr(df.index[i - 1], "isoformat") else str(df.index[i - 1]),
            })

    return fvgs


def detect_supply_demand_zones(df, lookback=50):
    """
    Detect Supply and Demand zones based on strong price reactions.

    Demand zone: area where price sharply bounced upward
    Supply zone: area where price sharply dropped
    """
    zones = []
    atr = (df["high"] - df["low"]).rolling(14).mean()
    n = len(df)
    start = max(0, n - lookback)

    for i in range(start + 2, n - 1):
        body = abs(df["close"].iloc[i] - df["open"].iloc[i])
        threshold = atr.iloc[i] * 2.0 if not pd.isna(atr.iloc[i]) else 0

        if body > threshold:
            # Strong bullish candle -> demand zone at its base
            if df["close"].iloc[i] > df["open"].iloc[i]:
                zones.append({
                    "type": "demand",
                    "top": df["open"].iloc[i],
                    "bottom": df["low"].iloc[i],
                    "index": i,
                    "strength": float(body / atr.iloc[i]) if not pd.isna(atr.iloc[i]) and atr.iloc[i] > 0 else 1.0,
                    "timestamp": str(df.index[i]) if hasattr(df.index[i], "isoformat") else str(df.index[i]),
                })

            # Strong bearish candle -> supply zone at its top
            if df["close"].iloc[i] < df["open"].iloc[i]:
                zones.append({
                    "type": "supply",
                    "top": df["high"].iloc[i],
                    "bottom": df["open"].iloc[i],
                    "index": i,
                    "strength": float(body / atr.iloc[i]) if not pd.isna(atr.iloc[i]) and atr.iloc[i] > 0 else 1.0,
                    "timestamp": str(df.index[i]) if hasattr(df.index[i], "isoformat") else str(df.index[i]),
                })

    return zones


def detect_liquidity_sweeps(df, left=5, right=2):
    """
    Detect liquidity sweeps / stop hunts.

    A liquidity sweep occurs when price briefly breaks above a swing high
    or below a swing low and then reverses, indicating stop-loss hunting
    by institutional players.
    """
    sweeps = []
    df = detect_swing_points(df, left=left, right=right)

    recent_swing_highs = []
    recent_swing_lows = []

    for i in range(len(df)):
        if df["swing_high"].iloc[i]:
            recent_swing_highs.append({"price": df["high"].iloc[i], "index": i})
        if df["swing_low"].iloc[i]:
            recent_swing_lows.append({"price": df["low"].iloc[i], "index": i})

        # Check for sweep of a high (wick above then close below)
        for sh in recent_swing_highs[-5:]:
            if (
                df["high"].iloc[i] > sh["price"]
                and df["close"].iloc[i] < sh["price"]
                and i != sh["index"]
            ):
                sweeps.append({
                    "type": "bearish_sweep",
                    "index": i,
                    "sweep_level": sh["price"],
                    "high": df["high"].iloc[i],
                    "close": df["close"].iloc[i],
                    "timestamp": str(df.index[i]) if hasattr(df.index[i], "isoformat") else str(df.index[i]),
                })

        # Check for sweep of a low (wick below then close above)
        for sl in recent_swing_lows[-5:]:
            if (
                df["low"].iloc[i] < sl["price"]
                and df["close"].iloc[i] > sl["price"]
                and i != sl["index"]
            ):
                sweeps.append({
                    "type": "bullish_sweep",
                    "index": i,
                    "sweep_level": sl["price"],
                    "low": df["low"].iloc[i],
                    "close": df["close"].iloc[i],
                    "timestamp": str(df.index[i]) if hasattr(df.index[i], "isoformat") else str(df.index[i]),
                })

    return sweeps


def generate_signals(df):
    """
    Generate trading signals by combining all SMC analysis components.

    Signal scoring system:
    - CHoCH in direction: +3 / -3
    - BOS in direction: +2 / -2
    - Price near demand/supply zone: +2 / -2
    - Bullish/Bearish OB: +1.5 / -1.5
    - FVG alignment: +1 / -1
    - Liquidity sweep: +2 / -2

    Score > 4: Strong Buy
    Score > 2: Buy
    Score < -4: Strong Sell
    Score < -2: Sell
    Otherwise: Neutral
    """
    df = detect_market_structure(df)
    order_blocks = detect_order_blocks(df)
    fvgs = detect_fair_value_gaps(df)
    zones = detect_supply_demand_zones(df)
    sweeps = detect_liquidity_sweeps(df)

    signals = []
    current_price = df["close"].iloc[-1]

    score = 0.0
    reasons = []

    # 1. Market structure
    last_structure = None
    for s in reversed(df["structure"].tolist()):
        if s is not None:
            last_structure = s
            break

    if last_structure:
        if last_structure["type"] == "CHoCH":
            if last_structure["direction"] == "bullish":
                score += 3
                reasons.append("CHoCH Bullish reversal detected")
            else:
                score -= 3
                reasons.append("CHoCH Bearish reversal detected")
        elif last_structure["type"] == "BOS":
            if last_structure["direction"] == "bullish":
                score += 2
                reasons.append("BOS Bullish continuation")
            else:
                score -= 2
                reasons.append("BOS Bearish continuation")

    # 2. Supply/Demand zones
    for zone in zones[-10:]:
        if zone["type"] == "demand":
            if zone["bottom"] <= current_price <= zone["top"] * 1.002:
                score += 2
                reasons.append(f"Price at Demand Zone ({zone['bottom']:.5f} - {zone['top']:.5f})")
        elif zone["type"] == "supply":
            if zone["bottom"] * 0.998 <= current_price <= zone["top"]:
                score -= 2
                reasons.append(f"Price at Supply Zone ({zone['bottom']:.5f} - {zone['top']:.5f})")

    # 3. Order Blocks
    for ob in order_blocks[-5:]:
        if ob["type"] == "bullish_ob":
            if ob["bottom"] <= current_price <= ob["top"] * 1.001:
                score += 1.5
                reasons.append(f"Price at Bullish OB ({ob['bottom']:.5f} - {ob['top']:.5f})")
        elif ob["type"] == "bearish_ob":
            if ob["bottom"] * 0.999 <= current_price <= ob["top"]:
                score -= 1.5
                reasons.append(f"Price at Bearish OB ({ob['bottom']:.5f} - {ob['top']:.5f})")

    # 4. Fair Value Gaps
    for fvg in fvgs[-5:]:
        if fvg["type"] == "bullish_fvg":
            if fvg["bottom"] <= current_price <= fvg["top"]:
                score += 1
                reasons.append("Price filling Bullish FVG")
        elif fvg["type"] == "bearish_fvg":
            if fvg["bottom"] <= current_price <= fvg["top"]:
                score -= 1
                reasons.append("Price filling Bearish FVG")

    # 5. Liquidity sweeps (recent)
    for sweep in sweeps[-3:]:
        recency = len(df) - sweep["index"]
        if recency <= 5:
            if sweep["type"] == "bullish_sweep":
                score += 2
                reasons.append("Recent Bullish liquidity sweep (stop hunt)")
            elif sweep["type"] == "bearish_sweep":
                score -= 2
                reasons.append("Recent Bearish liquidity sweep (stop hunt)")

    # Determine signal
    if score >= 4:
        signal_type = "STRONG BUY"
    elif score >= 2:
        signal_type = "BUY"
    elif score <= -4:
        signal_type = "STRONG SELL"
    elif score <= -2:
        signal_type = "SELL"
    else:
        signal_type = "NEUTRAL"

    # Calculate entry, stop loss, and take profit
    atr_val = (df["high"] - df["low"]).rolling(14).mean().iloc[-1]
    if pd.isna(atr_val):
        atr_val = abs(df["high"].iloc[-1] - df["low"].iloc[-1])

    entry = current_price
    if "BUY" in signal_type:
        stop_loss = entry - atr_val * 1.5
        take_profit = entry + atr_val * 3.0
    elif "SELL" in signal_type:
        stop_loss = entry + atr_val * 1.5
        take_profit = entry - atr_val * 3.0
    else:
        stop_loss = None
        take_profit = None

    signal = {
        "signal": signal_type,
        "score": round(score, 2),
        "entry": round(entry, 5),
        "stop_loss": round(stop_loss, 5) if stop_loss else None,
        "take_profit": round(take_profit, 5) if take_profit else None,
        "risk_reward": "1:2" if stop_loss else None,
        "reasons": reasons,
        "current_price": round(current_price, 5),
        "trend": df["trend"].iloc[-1] if "trend" in df.columns else "neutral",
    }

    analysis = {
        "signal": signal,
        "order_blocks": order_blocks[-10:],
        "fair_value_gaps": fvgs[-10:],
        "supply_demand_zones": zones[-10:],
        "liquidity_sweeps": sweeps[-5:],
        "market_structure": [
            s for s in df["structure"].tolist() if s is not None
        ][-10:],
    }

    return analysis
