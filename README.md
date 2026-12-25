# NSE Moving Averages Swing Desk

Auto-refreshing, multi-segment NSE Swing Trading dashboard translating the **Freedom Trades Edition 92** (*Vladislav — "How I use Moving Averages for Swing Trading?"*) moving-average playbook and its **Proposed NSE Enhancements** into a live, ready-to-use GitHub Pages application.

## Live Auto-Refreshing Dashboard
- **GitHub Pages:** https://arvinarora-ops.github.io/nse-ma-swing-dashboard/

## Four Dedicated Pages (Multi-Segment)
1. **Page 1 — Nifty MidSmallcap 400 (`#midsmall400`)**: Nifty Midcap 150 + Nifty Smallcap 250 constituents (high-beta swing alpha universe, excluding Nifty 100 large-caps).
2. **Page 2 — NSE 500 (`#nse500`)**: Full liquid Nifty 500 institutional universe (with Cap Tier and F&O/Cash filters).
3. **Page 3 — NSE Cash (`#nsecash`)**: Liquid pure NSE Cash equities (outside Nifty 500, dynamically screened for daily turnover and established 200 DMA history).
4. **Page 4 — Regime, Sectors & Journal (`#playbook`)**: Broad market regime monitor (Nifty 50, Nifty 500, Midcap 50, Smallcap 250), 12-sector NSE Relative Strength matrix, standalone Position Sizing & 1:2 R:R Calculator, persistent local Trade Journal with Expectancy in R, and full Handbook Quick Reference.

## Core Principles Implemented
### Article Method (Freedom Trades Core)
- **Four Daily Moving Averages**:
  - **10 DMA**: Final-portion trailing exit (`Hold >10`, `Intraday Dip Held`, or `Daily Close <10 Exit`), plus **9 DMA** short-trailing reference.
  - **20 DMA**: Primary swing entry reference (first pullback, undercut & reclaim, tight consolidations).
  - **50 DMA**: Medium-term leader filter (tracks repeated 50 DMA losses over the last 20 sessions).
  - **200 DMA**: Long-term environment & stock filter (avoids routine longs below 200 DMA).
- **SMA vs EMA System Mode**: Defaults to **SMA** across all four averages per handbook recommendation, with a clean system-wide **EMA** switch (and discipline reminder not to switch trade by trade).
- **7 ATR Extension Trim Monitor**: Computes `(Close − 50 DMA) / ATR(14)` to highlight extended swings reaching the ~7 ATR trim zone.
- **Choppy / Sideways Noise Detector**: Flags stocks with flat 10/20/50 averages and repeated 20 DMA whipsaw crosses.

### Proposed NSE Enhancements (Clearly Separated & Toggleable)
- **Three Scanners + Tight Base**:
  1. **Breakout**: Confirmed uptrend, close above 20-day resistance, volume ≥ 1.5× 10-day average.
  2. **First 20-DMA Pullback**: Orderly pullback toward rising 20 DMA with range contraction / drying volume.
  3. **Undercut & Reclaim**: Brief undercut of 20/50 DMA followed by a decisive reclaim close.
- **Secondary Confirmation**: `RSI(14)` [55–70], `MACD(12,26,9)` histogram positive & rising, `Supertrend(10,3)` daily state, Relative Strength vs Nifty 500 & Sector, and 10-day average turnover (₹ Cr).
- **Interactive Stock Chart & Trade Planner Modal**: Click any stock to inspect its 120-day daily candlestick chart (`lightweight-charts`) with 10/20/50/200 MA + Supertrend(10,3) overlays, Entry/Stop/2R/7-ATR price lines, live rupee-risk Position Sizer, auto-evaluated 12-point Pre-Trade Checklist, and 1-click Trade Journal logging.

## Auto-Refresh Architecture
- **Scheduled GitHub Actions** ([`.github/workflows/auto-refresh-swing-ma.yml`](.github/workflows/auto-refresh-swing-ma.yml)): Runs `fetch_swing_ma_data.py` + `build_dashboard.py` on staggered NSE market-hour slots (Mon–Fri 09:38–15:23 IST + 15:42 & 16:17 IST post-close EOD settlement) and supports manual `workflow_dispatch`.
- **In-Browser Auto-Refresh & Live Overlay**: Automatically syncs the latest GitHub snapshot on open, tab focus, and configurable intervals (`1m / 5m / 15m`), plus overlays real-time NSE quotes and MAs on demand via **Refresh Live**.

## Local Development
```bash
python3 fetch_swing_ma_data.py swing_ma_data.json
python3 build_dashboard.py index.html
python3 server.py 8080
```

> **Educational Notice:** This dashboard is an educational trading framework adapting Freedom Trades Edition 92 and proposed NSE enhancements. It is not personalised investment advice. Verify live prices, liquidity, corporate actions, and earnings calendars before taking any trade.
