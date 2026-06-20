"""
Service: Anomaly Detection
Member 2 — Feature B/C, Step C4
Learning: rolling windows, z-score, exponential smoothing, budget projection
"""
import time
from collections import deque
from dataclasses import dataclass, field

# Rolling window size (seconds of history to keep)
WINDOW = 60


@dataclass
class RollingStats:
    """Maintains a sliding window of values and computes live statistics."""
    window: int = WINDOW
    values: deque = field(default_factory=lambda: deque(maxlen=WINDOW))

    def add(self, v: float):
        self.values.append(v)

    @property
    def mean(self) -> float:
        return sum(self.values) / len(self.values) if self.values else 0

    @property
    def std(self) -> float:
        if len(self.values) < 2:
            return 0
        m = self.mean
        return (sum((x - m) ** 2 for x in self.values) / len(self.values)) ** 0.5

    def is_spike(self, value: float, threshold_sigma: float = 3.0) -> bool:
        """Returns True if value is more than threshold_sigma standard deviations above mean."""
        return self.std > 0 and (value - self.mean) > threshold_sigma * self.std


# Per-metric rolling stats (shared state across requests — fine for a single process)
_metric_stats: dict[str, RollingStats] = {}


def check_metric_spike(metric_name: str, value: float) -> bool:
    if metric_name not in _metric_stats:
        _metric_stats[metric_name] = RollingStats()
    stats = _metric_stats[metric_name]
    is_spike = stats.is_spike(value)
    stats.add(value)
    return is_spike


# --- Token budget projection ---
@dataclass
class BudgetTracker:
    """
    Tracks cumulative token cost against a budget cap.
    Uses exponential smoothing to project time-to-exhaustion.
    Learning: exponential smoothing formula: S_t = alpha * x_t + (1-alpha) * S_{t-1}
    """
    budget_usd: float
    alpha: float = 0.3          # smoothing factor (0=slow, 1=fast response)
    _total_cost: float = 0.0
    _smoothed_rate: float = 0.0  # smoothed $/second burn rate
    _last_ts: float = field(default_factory=time.time)

    def record_cost(self, cost_usd: float):
        now = time.time()
        dt = max(now - self._last_ts, 1.0)
        rate = cost_usd / dt

        # Exponential smoothing update
        self._smoothed_rate = self.alpha * rate + (1 - self.alpha) * self._smoothed_rate
        self._total_cost += cost_usd
        self._last_ts = now

    @property
    def budget_used_pct(self) -> float:
        return min(100.0, 100 * self._total_cost / self.budget_usd) if self.budget_usd else 0

    @property
    def seconds_to_exhaustion(self) -> float | None:
        remaining = self.budget_usd - self._total_cost
        if self._smoothed_rate <= 0 or remaining <= 0:
            return None
        return remaining / self._smoothed_rate

    def is_overrun_projected(self, horizon_seconds: float = 86400) -> bool:
        """Returns True if budget will be exhausted within horizon_seconds at current rate."""
        t = self.seconds_to_exhaustion
        return t is not None and t < horizon_seconds


# Global budget tracker (per-service singleton)
_budget_tracker: BudgetTracker | None = None


def get_budget_tracker(budget_usd: float = 500.0) -> BudgetTracker:
    global _budget_tracker
    if _budget_tracker is None:
        _budget_tracker = BudgetTracker(budget_usd=budget_usd)
    return _budget_tracker
