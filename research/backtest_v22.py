#!/usr/bin/env python3
"""Research-only backtest for XVITOR TRADE AI V2.2.

Input CSV columns: timestamp,symbol,open,high,low,close,volume
Use 5-minute OHLCV candles. No network calls and no live orders are possible.
"""
import argparse
import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

STAKE = 50.0
FEE = 0.001          # per side
SLIPPAGE = 0.0005    # conservative assumed slippage per side
STOP = 0.02
TARGET = 0.03
COOLDOWN_BARS = 12
MAX_HOLD_BARS = 48


@dataclass
class Candle:
    timestamp: str
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float


def ema(values, period):
    if len(values) < period:
        return None
    value = sum(values[:period]) / period
    alpha = 2.0 / (period + 1)
    for item in values[period:]:
        value += alpha * (item - value)
    return value


def rsi(values, period=14):
    if len(values) <= period:
        return None
    changes = [values[i] - values[i - 1] for i in range(1, len(values))]
    gains = [max(change, 0.0) for change in changes[-period:]]
    losses = [max(-change, 0.0) for change in changes[-period:]]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0 if avg_gain else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def load_candles(path):
    grouped = defaultdict(list)
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        required = {"timestamp", "symbol", "open", "high", "low", "close", "volume"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("CSV precisa das colunas: " + ", ".join(sorted(required)))
        for row in reader:
            candle = Candle(
                row["timestamp"], row["symbol"].upper(),
                float(row["open"]), float(row["high"]), float(row["low"]),
                float(row["close"]), float(row["volume"]),
            )
            if min(candle.open, candle.high, candle.low, candle.close) <= 0:
                raise ValueError("Preço inválido no CSV")
            if candle.high < max(candle.open, candle.close, candle.low):
                raise ValueError("Máxima inconsistente no CSV")
            if candle.low > min(candle.open, candle.close, candle.high):
                raise ValueError("Mínima inconsistente no CSV")
            grouped[candle.symbol].append(candle)
    for symbol in grouped:
        grouped[symbol].sort(key=lambda item: item.timestamp)
    return grouped


def entry_signal(history):
    closes = [c.close for c in history]
    if len(closes) < 36:
        return False
    fast, slow = ema(closes, 12), ema(closes, 36)
    momentum = closes[-1] / closes[-4] - 1.0
    strength = rsi(closes, 14)
    volumes = [c.volume for c in history[-20:]]
    if not volumes or sum(volumes[:-1]) <= 0:
        return False
    avg_volume = sum(volumes[:-1]) / (len(volumes) - 1)
    volume_ok = history[-1].volume >= avg_volume * 1.05
    return (
        fast is not None and slow is not None and strength is not None
        and fast > slow and closes[-1] > fast
        and 0.001 <= momentum <= 0.012
        and 50 <= strength <= 68 and volume_ok
    )


def backtest(candles):
    trades = []
    position = None
    cooldown_until = -1
    for index, candle in enumerate(candles):
        if position:
            stop_price = position["entry"] * (1 - STOP)
            target_price = position["entry"] * (1 + TARGET)
            exit_price = None
            reason = None
            # Conservative assumption: if both levels touch in one candle, count stop first.
            if candle.open <= stop_price:
                exit_price, reason = candle.open, "stop_gap"
            elif candle.open >= target_price:
                exit_price, reason = target_price, "take_profit"
            elif candle.low <= stop_price:
                exit_price, reason = stop_price, "stop_loss"
            elif candle.high >= target_price:
                exit_price, reason = target_price, "take_profit"
            elif index - position["index"] >= MAX_HOLD_BARS:
                exit_price, reason = candle.close, "time_exit"
            if exit_price is not None:
                executed_exit = exit_price * (1 - SLIPPAGE)
                proceeds = position["quantity"] * executed_exit * (1 - FEE)
                pnl = proceeds - STAKE
                trades.append({
                    "symbol": candle.symbol, "entry_time": position["time"],
                    "exit_time": candle.timestamp, "reason": reason,
                    "pnl": pnl, "return_pct": pnl / STAKE * 100,
                })
                position = None
                cooldown_until = index + COOLDOWN_BARS
                continue

        if position is None and index > cooldown_until and index >= 200:
            # Limit indicator recalculation to the latest 200 completed candles.
            # This keeps EMA36 warm-up sufficiently long while avoiding quadratic runtime.
            # Signal uses completed candles only; execution occurs at next candle open.
            history = candles[index - 200:index]
            if entry_signal(history):
                executed_entry = candle.open * (1 + SLIPPAGE)
                quantity = STAKE / (executed_entry * (1 + FEE))
                position = {
                    "entry": executed_entry, "quantity": quantity,
                    "index": index, "time": candle.timestamp,
                }

    if position and candles:
        last = candles[-1]
        executed_exit = last.close * (1 - SLIPPAGE)
        proceeds = position["quantity"] * executed_exit * (1 - FEE)
        pnl = proceeds - STAKE
        trades.append({
            "symbol": last.symbol, "entry_time": position["time"],
            "exit_time": last.timestamp, "reason": "end_of_data",
            "pnl": pnl, "return_pct": pnl / STAKE * 100,
        })
    return trades


def main():
    parser = argparse.ArgumentParser(description="Backtest V2.2 (somente pesquisa)")
    parser.add_argument("csv", help="CSV de candles OHLCV de 5 minutos")
    args = parser.parse_args()
    grouped = load_candles(args.csv)
    all_trades = []
    for symbol, candles in sorted(grouped.items()):
        trades = backtest(candles)
        all_trades.extend(trades)
        net = sum(t["pnl"] for t in trades)
        wins = sum(t["pnl"] > 0 for t in trades)
        print(f"{symbol}: {len(trades)} trades | líquido R$ {net:.2f} | "
              f"acerto {wins}/{len(trades)}")
    total = sum(t["pnl"] for t in all_trades)
    print(f"SOMA ISOLADA (não é carteira): {len(all_trades)} trades | R$ {total:.2f}")
    print("ATENÇÃO: simulação histórica não garante resultado futuro; "
          "não representa execução real nem deve ser usada como promessa de lucro.")


if __name__ == "__main__":
    main()
