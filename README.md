# NDS Forex Signal Provider

A **Smart Money Concepts (SMC)** based forex signal provider system with a live chart UI, real-time signal generation, and multi-pair market analysis.

## Features

- **Live Interactive Chart** — Powered by TradingView Lightweight Charts with candlestick and volume display
- **SMC Strategy Engine** — Full implementation of institutional trading concepts:
  - **Market Structure** — Break of Structure (BOS) and Change of Character (CHoCH) detection
  - **Order Blocks (OB)** — Institutional entry zone identification
  - **Fair Value Gaps (FVG)** — Price imbalance detection
  - **Supply & Demand Zones** — Key reaction areas based on strong price moves
  - **Liquidity Sweeps** — Stop-hunt / liquidity grab detection
- **Signal Generation** — Composite scoring system combining all SMC components
- **Multi-Pair Scanner** — Scans 16 forex pairs simultaneously for trading signals
- **Real-Time Prices** — Live market watch with bid/ask and spreads
- **7 Timeframes** — M1, M5, M15, M30, H1, H4, D1
- **Professional UI** — Dark theme dashboard with chart overlays and analysis panels

## Screenshot

The dashboard features three panels:
1. **Left** — Market Watch with live prices for 16 pairs
2. **Center** — Interactive chart with SMC overlays (OB, FVG, S/D zones, sweeps)
3. **Right** — Signal details, analysis reasons, component counts, and pair scanner

## Quick Start

### Prerequisites

- Python 3.9+

### Installation

```bash
# Clone the repository
git clone https://github.com/hamahasan441-png/Nds.git
cd Nds

# Install dependencies
pip install -r requirements.txt

# Run the application
python app.py
```

Then open [http://localhost:5000](http://localhost:5000) in your browser.

## API Endpoints

| Endpoint | Description |
|---|---|
| `GET /api/candles?pair=EUR/USD&timeframe=H1` | Get OHLCV candle data |
| `GET /api/analysis?pair=EUR/USD&timeframe=H1` | Get full SMC analysis and signal |
| `GET /api/prices` | Get live prices for all pairs |
| `GET /api/price?pair=EUR/USD` | Get live price for a single pair |
| `GET /api/signals/all?timeframe=H1` | Get signals for all pairs |

## How It Works

### Signal Scoring System

The engine combines multiple SMC components into a composite score:

| Component | Bullish Score | Bearish Score |
|---|---|---|
| Change of Character (CHoCH) | +3 | -3 |
| Break of Structure (BOS) | +2 | -2 |
| Price at Demand/Supply Zone | +2 | -2 |
| Price at Order Block | +1.5 | -1.5 |
| Fair Value Gap alignment | +1 | -1 |
| Liquidity Sweep | +2 | -2 |

**Signal levels:**
- Score ≥ 4: **STRONG BUY**
- Score ≥ 2: **BUY**
- Score ≤ -4: **STRONG SELL**
- Score ≤ -2: **SELL**
- Otherwise: **NEUTRAL**

## Project Structure

```
Nds/
├── app.py              # Flask application with API routes
├── smc_engine.py       # SMC strategy engine (signals, OB, FVG, S/D, BOS/CHoCH)
├── data_provider.py    # Market data generation and caching
├── requirements.txt    # Python dependencies
├── templates/
│   └── index.html      # Main dashboard template
└── static/
    ├── css/
    │   └── style.css   # Dashboard styles
    └── js/
        └── app.js      # Frontend chart and UI logic
```

## Supported Pairs

EUR/USD, GBP/USD, USD/JPY, USD/CHF, AUD/USD, NZD/USD, USD/CAD, EUR/GBP, EUR/JPY, GBP/JPY, AUD/JPY, EUR/AUD, GBP/AUD, EUR/CAD, GBP/CAD, XAU/USD

## Disclaimer

This system is for **educational and research purposes only**. It does not constitute financial advice. Trading forex involves significant risk of loss. Always do your own research and consult a licensed financial advisor before trading.
