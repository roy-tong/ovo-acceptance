#!/usr/bin/env python3
"""Convert host usage JSONL into an eval cost ledger.

The input is a host/session usage log with input_tokens, output_tokens and a
model name. The output is a ledger with token totals and USD cost. Without a
real host log this remains a fixture; it is not evidence of a real host run.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

# List prices per 1M tokens, from the public pricing snapshot used by Verovo.
PRICES = {
    "claude-sonnet-5.5": (2.0, 10.0),
    "claude-opus-5.5": (4.0, 20.0),
    "claude-haiku-5.5": (0.10, 0.50),
    "gemini-4-neon": (3.0, 15.0),
    "gemini-4-hydrogen": (1.5, 7.5),
    "command-r-plus": (2.5, 10.0),
    "mistral-large": (0.5, 1.5),
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--usage", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--currency", default="USD")
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.usage.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    by_model = defaultdict(lambda: {"input_tokens": 0, "output_tokens": 0, "cost": 0.0})
    total_in = total_out = 0
    total_cost = 0.0
    for row in rows:
        model = str(row.get("model") or "unknown")
        input_tokens = int(row.get("input_tokens") or 0)
        output_tokens = int(row.get("output_tokens") or 0)
        price = PRICES.get(model)
        cost = 0.0
        if price:
            cost = input_tokens / 1_000_000 * price[0] + output_tokens / 1_000_000 * price[1]
        by_model[model]["input_tokens"] += input_tokens
        by_model[model]["output_tokens"] += output_tokens
        by_model[model]["cost"] += cost
        total_in += input_tokens
        total_out += output_tokens
        total_cost += cost
    ledger = {
        "schema": "ovo.eval-cost-ledger/1",
        "source": str(args.usage),
        "currency": args.currency,
        "rows": len(rows),
        "input_tokens": total_in,
        "output_tokens": total_out,
        "total_cost": round(total_cost, 6),
        "by_model": {model: {"input_tokens": value["input_tokens"],
                             "output_tokens": value["output_tokens"],
                             "cost": round(value["cost"], 6)}
                     for model, value in sorted(by_model.items())},
        "boundary": "Fixture/ledger only; not proof of a real host run or incremental value.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    print("wrote %s: %d rows, %d input, %d output, $%.6f"
          % (args.out, len(rows), total_in, total_out, total_cost))


if __name__ == "__main__":
    main()
