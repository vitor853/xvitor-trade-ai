#!/usr/bin/env python3
"""Baixa candles históricos spot de 5 minutos da Binance para pesquisa."""
import argparse
import csv
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

BASES = [
    "https://data-api.binance.vision",
    "https://api.binance.com",
]
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
INTERVAL = "5m"
LIMIT = 1000
COLUMNS = ["timestamp", "symbol", "open", "high", "low", "close", "volume"]


def fetch_symbol(session, symbol, start_ms, end_ms):
    rows = []
    cursor = start_ms
    while cursor < end_ms:
        params = {
            "symbol": symbol,
            "interval": INTERVAL,
            "startTime": cursor,
            "endTime": end_ms,
            "limit": LIMIT,
        }
        last_error = None
        data = None
        for base in BASES:
            try:
                response = session.get(base + "/api/v3/klines", params=params, timeout=30)
                response.raise_for_status()
                data = response.json()
                break
            except Exception as exc:
                last_error = exc
        if data is None:
            raise RuntimeError(f"Falha ao baixar {symbol}: {last_error}")
        if not data:
            break
        for k in data:
            open_time = int(k[0])
            if open_time >= end_ms:
                continue
            stamp = datetime.fromtimestamp(open_time / 1000, timezone.utc)
            rows.append([
                stamp.isoformat().replace("+00:00", "Z"),
                symbol, k[1], k[2], k[3], k[4], k[5],
            ])
        next_cursor = int(data[-1][0]) + 5 * 60 * 1000
        if next_cursor <= cursor:
            raise RuntimeError(f"Paginação não avançou para {symbol}")
        cursor = next_cursor
        time.sleep(0.15)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--output", default="research/candles_5m.csv")
    args = parser.parse_args()
    if not 30 <= args.days <= 365:
        raise SystemExit("Escolha um período entre 30 e 365 dias.")
    end = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    end_ms = int(end.timestamp() * 1000)
    start = end - timedelta(days=args.days)
    start_ms = int(start.timestamp() * 1000)
    session = requests.Session()
    session.headers.update({"User-Agent": "XVITOR-TRADE-AI-research/1.0"})
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        for symbol in SYMBOLS:
            rows = fetch_symbol(session, symbol, start_ms, end_ms)
            writer.writerows(rows)
            count += len(rows)
            print(f"{symbol}: {len(rows)} candles baixados")
    print(f"Arquivo criado: {output} | total: {count} candles")
    print("Fonte: candles spot públicos da Binance; valores em USDT, sem chave de API.")


if __name__ == "__main__":
    main()
