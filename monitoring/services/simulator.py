"""
Workload Simulator — emits realistic metrics every second
Member 2 — Feature B, Step B3
Learning: Python asyncio, sinusoidal load patterns, spike injection
"""
import asyncio
import math
import random
import time
import aiosqlite
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "db" / "infra_saas.db"

# Simulate a day-shaped load curve: traffic peaks at midday
def _load_factor(t: float) -> float:
    """Returns 0.2–1.0 simulating daily traffic pattern."""
    hour = (t % 86400) / 3600   # simulate hour-of-day
    return 0.2 + 0.8 * max(0, math.sin(math.pi * (hour - 6) / 12))


async def start_simulator():
    """
    Runs forever in the background.
    Every second it inserts a row for each metric type.
    Occasionally injects spikes to trigger anomaly detection.
    """
    spike_counter = 0
    async with aiosqlite.connect(DB_PATH) as db:
        while True:
            t = time.time()
            load = _load_factor(t)
            spike = spike_counter < 5 and random.random() < 0.02  # 2% chance of spike
            if spike:
                spike_counter += 1

            cpu     = min(98, load * 60 + random.gauss(0, 5) + (40 if spike else 0))
            mem     = min(95, load * 50 + random.gauss(0, 3) + (20 if spike else 0))
            gpu     = min(99, load * 70 + random.gauss(0, 8) + (25 if spike else 0)) if random.random() > 0.3 else 0
            latency = max(50, load * 800 + random.gauss(0, 50) + (500 if spike else 0))
            errors  = max(0, random.gauss(0.5, 0.3) + (5 if spike else 0))

            rows = [
                (t, "cpu_pct",    round(cpu, 2)),
                (t, "mem_pct",    round(mem, 2)),
                (t, "gpu_pct",    round(gpu, 2)),
                (t, "latency_ms", round(latency, 2)),
                (t, "error_rate", round(errors, 3)),
            ]
            await db.executemany(
                "INSERT INTO metrics (ts, name, value) VALUES (?, ?, ?)", rows
            )
            await db.commit()
            await asyncio.sleep(1)
