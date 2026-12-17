import os
import requests
from datetime import datetime, timezone

SPOT_BASE = os.getenv("BINANCE_SPOT_BASE", "https://data-api.binance.vision")
FUTURES_BASE = os.getenv("BINANCE_FUTURES_BASE", "https://data-api.binance.vision")

def fetch_json(url):
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    return resp.json()


def main():
    # 1. Fetch all spot 24h tickers
    tickers = fetch_json(f"{SPOT_BASE}/api/v3/ticker/24hr")

    # 2. Find BTC's USDT quote volume (the threshold base)
    btc = next((t for t in tickers if t["symbol"] == "BTCUSDT"), None)
    if not btc:
        raise RuntimeError("BTCUSDT ticker not found")
    btc_volume = float(btc["quoteVolume"])
    threshold = btc_volume * 0.001  # 0.1%

    # 3. Filter USDT pairs above threshold (excluding stablecoin-to-stablecoin noise)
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
            })

    # 4. Fetch active USDⓈ-M perpetual futures
    fut_info = fetch_json(f"{FUTURES_BASE}/fapi/v1/exchangeInfo")
    futures_symbols = {
        s["symbol"]
        for s in fut_info["symbols"]
        if s.get("contractType") == "PERPETUAL" and s.get("status") == "TRADING"
    }

    # 5. Cross-reference
    for c in candidates:
        c["has_futures"] = c["symbol"] in futures_symbols

    # 6. Sort and output
    candidates.sort(key=lambda x: x["volume_usdt"], reverse=True)

    lines = [
        f"# Binance Spot Volume > 0.1% of BTC ({datetime.now(timezone.utc).isoformat()})",
        "",
        f"BTC 24h USDT volume: **{btc_volume:,.2f}**",
        f"Threshold (0.1%): **{threshold:,.2f} USDT**",
        f"Coins above threshold: **{len(candidates)}**",
        "",
        "| Rank | Symbol | 24h Volume (USDT) | % of BTC | Futures? |",
        "|------|--------|-------------------|----------|----------|",
    ]
    for i, c in enumerate(candidates, 1):
        fut = "✅" if c["has_futures"] else "❌"
        lines.append(
            f"| {i} | {c['symbol']} | {c['volume_usdt']:,.0f} | {c['pct_of_btc']:.2f}% | {fut} |"
        )

    with open("results.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"Done. {len(candidates)} coins written to results.md")

if __name__ == "__main__":
    main()
