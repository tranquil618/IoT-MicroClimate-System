"""Time-series fitting & short-term forecasting engine (Module C).

Contract (docs/interface_spec.md Section 4.2 /predict):
- Input: list of {"timestamp": ISO8601, "value": float} sorted ascending
- Must handle non-uniform intervals (10 / 20 / 30 min) by using actual timestamps
  converted to elapsed hours/minutes instead of raw array index.
- Supported models: "poly" (default), "ridge", "holt", "rf".
- Output: {"metrics": {"rmse": ..., "mae": ..., "r2": ...}, "history": [...], "fitted": [...], "forecast": [...]}
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List


def predict_series(
    series: List[Dict[str, Any]],
    horizon: int = 12,
    model: str = "poly",
) -> Dict[str, Any]:
    """Fit historical series and forecast future `horizon` steps.

    TODO (模块 C): 替换为基于真实时间轴的多项式回归 / 滞后特征岭回归 / 指数平滑 / 随机森林实现，
    并计算真实 RMSE、MAE、R² 指标。当前为可运行占位基线（线性外推），供前期接口联调使用。
    """
    if len(series) < 2:
        return {
            "model": model,
            "metrics": {"rmse": 0.0, "mae": 0.0, "r2": 0.0},
            "history": series,
            "fitted": series,
            "forecast": [],
        }

    # Baseline linear trend placeholder so Member D can integrate immediately
    last_ts = datetime.fromisoformat(series[-1]["timestamp"])
    last_val = float(series[-1]["value"])
    prev_val = float(series[-2]["value"])
    slope = (last_val - prev_val) * 0.25

    forecast = []
    for step in range(1, horizon + 1):
        next_ts = (last_ts + timedelta(minutes=20 * step)).isoformat(timespec="seconds")
        forecast.append({"timestamp": next_ts, "value": round(last_val + slope * step, 2)})

    return {
        "model": model,
        "metrics": {"rmse": 0.0, "mae": 0.0, "r2": 0.0},
        "history": series,
        "fitted": series,
        "forecast": forecast,
    }
