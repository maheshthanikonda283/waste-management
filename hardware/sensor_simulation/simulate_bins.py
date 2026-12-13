"""Periodic IoT smart bin telemetry simulator pushing readings to the FastAPI backend."""
import argparse
import random
import time
import requests


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", type=str, default="http://127.0.0.1:8000")
    parser.add_argument("--interval", type=float, default=10.0)
    parser.add_argument("--cycles", type=int, default=3)
    args = parser.parse_args()

    bins = requests.get(f"{args.api}/api/bins", timeout=10).json()["bins"]
    print(f"Simulating telemetry for {len(bins)} bins across {args.cycles} cycles...")

    for cycle in range(args.cycles):
        for b in random.sample(bins, k=min(4, len(bins))):
            delta = random.uniform(1.0, 5.5)
            new_fill = min(100.0, b["fill_level_pct"] + delta)
            b["fill_level_pct"] = new_fill
            resp = requests.post(
                f"{args.api}/api/bins/readings",
                json={
                    "bin_id": b["id"],
                    "fill_level_pct": round(new_fill, 1),
                    "battery_pct": max(15.0, round(b["battery_pct"] - 0.1, 1)),
                    "source": "simulator",
                },
                timeout=10,
            )
            print(f"[Cycle {cycle+1}] {b['bin_code']} -> {resp.status_code} {resp.json()}")
        if cycle < args.cycles - 1:
            time.sleep(args.interval)


if __name__ == "__main__":
    main()
