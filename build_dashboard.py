#!/usr/bin/env python3
"""
Builds self-contained index.html from dashboard_template.html + swing_ma_data.json.
Embeds the latest verified multi-segment NSE snapshot for instant zero-latency load
while keeping live GitHub Raw / GitHub Pages / TradingView Scanner auto-refresh active.
"""

import json
import os
import sys


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    template_path = os.path.join(base_dir, "dashboard_template.html")
    data_path = os.path.join(base_dir, "swing_ma_data.json")
    out_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(base_dir, "index.html")

    with open(template_path, "r", encoding="utf-8") as f:
        template = f.read()

    with open(data_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    serialized = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    marker = "__EMBEDDED_SWING_MA_DATA__"
    if marker not in template:
        raise RuntimeError(f"Placeholder {marker} not found in {template_path}")

    html = template.replace(marker, serialized, 1)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)

    size_kb = os.path.getsize(out_path) / 1024.0
    counts = data.get("meta", {}).get("segmentCounts", {})
    print(
        f"[build_dashboard] Built {out_path} ({size_kb:.1f} KB) | "
        f"MidSmallcap 400: {counts.get('midsmall400', 0)}, "
        f"NSE 500: {counts.get('nse500', 0)}, "
        f"NSE Cash: {counts.get('nsecash', 0)}"
    )


if __name__ == "__main__":
    main()
