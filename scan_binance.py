import os
import csv
import requests
from datetime import datetime, timezone

# Official Binance public spot market-data mirror (works from GitHub US runners)
SPOT_BASE = os.getenv("BINANCE_SPOT_BASE", "https://data-api.binance.vision").rstrip("/")

HEADERS = {"User-Agent": "Mozilla/5.0"}

def fetch_json(url):
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.json()

def main():
    # 1. Fetch all Spot 24h tickers
    tickers = fetch_json(f"{SPOT_BASE}/api/v3/ticker/24hr")

    # 2. Get BTCUSDT 24h quote volume (USDT)
    btc = next((t for t in tickers if t["symbol"] == "BTCUSDT"), None)
    if not btc:
        raise RuntimeError("BTCUSDT ticker not found")

    btc_volume = float(btc["quoteVolume"])
    threshold = btc_volume * 0.001  # 0.1% of BTC USDT volume

    # 3. Filter USDT pairs above threshold
    stable_bases = {"USDC", "BUSD", "TUSD", "FDUSD", "DAI", "USDP", "EUR", "GBP", "AUD"}
    candidates = []

    for t in tickers:
        symbol = t["symbol"]
        if not symbol.endswith("USDT"):
            continue

        base = symbol[:-4]
        if base in stable_bases:
            continue

        vol = float(t["quoteVolume"])
        if vol > threshold:
            candidates.append({
                "symbol": symbol,
                "base": base,
                "volume_usdt": vol,
                "pct_of_btc": vol / btc_volume * 100,
                "price": float(t["lastPrice"]),
                "change_pct": float(t["priceChangePercent"]),
            })

    # 4. Sort highest volume first
    candidates.sort(key=lambda x: x["volume_usdt"], reverse=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    # 5. Write Markdown
    lines = [
        f"# Binance Spot Volume > 0.1% of BTC ({timestamp})",
        "",
        f"BTC 24h USDT volume: **{btc_volume:,.2f} USDT**",
        f"Threshold (0.1%): **{threshold:,.2f} USDT**",
        f"Coins above threshold: **{len(candidates)}**",
        "",
        "| Rank | Symbol | Price (USDT) | 24h Change | 24h Volume (USDT) | % of BTC |",
        "|------|--------|--------------|------------|-------------------|----------|",
    ]

    for i, c in enumerate(candidates, 1):
        lines.append(
            f"| {i} | {c['symbol']} | {c['price']:.6g} | {c['change_pct']:.2f}% | "
            f"{c['volume_usdt']:,.0f} | {c['pct_of_btc']:.2f}% |"
        )

    with open("results.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    # 6. Write CSV
    with open("results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "rank", "symbol", "base", "price_usdt",
            "change_pct_24h", "volume_usdt_24h", "pct_of_btc_volume"
        ])
        for i, c in enumerate(candidates, 1):
            writer.writerow([
                i,
                c["symbol"],
                c["base"],
                c["price"],
                round(c["change_pct"], 2),
                round(c["volume_usdt"], 2),
                round(c["pct_of_btc"], 4),
            ])

    print(f"Done. {len(candidates)} coins above {threshold:,.2f} USDT written to results.md and results.csv")

if __name__ == "__main__":
    main()