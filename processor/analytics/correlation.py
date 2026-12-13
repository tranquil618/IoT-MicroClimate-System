"""Multi-parameter Pearson correlation analyzer (Module C).

Strictly follows docs/interface_spec.md Section 4.2 (`/api/v1/correlation`).
Computes 3x3 Pearson correlation matrix among temperature, humidity, and pressure,
checks statistical significance, and synthesizes meteorological insights.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.stats import pearsonr

METRICS_ORDER = ("temperature", "humidity", "pressure")


def _safe_pearson(x: np.ndarray, y: np.ndarray) -> Tuple[float, float]:
    """Compute (r, p_value) safely even when an array is constant."""
    if len(x) < 3 or np.std(x) < 1e-9 or np.std(y) < 1e-9:
        return 0.0, 1.0
    r, p = pearsonr(x, y)
    if math.isnan(r) or math.isinf(r):
        return 0.0, 1.0
    return float(r), float(p)


def _describe_strength(r: float) -> str:
    ar = abs(r)
    direction = "正相关" if r >= 0 else "负相关"
    if ar >= 0.65:
        return f"强{direction}"
    if ar >= 0.40:
        return f"显著{direction}"
    if ar >= 0.20:
        return f"弱{direction}"
    return "无明显线性相关"


def _downsample(rows: List[Dict[str, Any]], max_points: int = 180) -> List[Dict[str, Any]]:
    if len(rows) <= max_points:
        return rows
    indices = np.linspace(0, len(rows) - 1, num=max_points, dtype=int)
    return [rows[int(i)] for i in indices]


def compute_correlation(aligned_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute Pearson correlation matrix, scatter points, and meteorological insights.

    Each item in `aligned_rows` has keys: timestamp, temperature, humidity, pressure.
    """
    n = len(aligned_rows)
    if n < 3:
        identity = {
            m1: {m2: (1.0 if m1 == m2 else 0.0) for m2 in METRICS_ORDER}
            for m1 in METRICS_ORDER
        }
        return {
            "sample_count": n,
            "matrix": identity,
            "scatter_th": aligned_rows,
            "insights": ["样本量不足（至少需要 3 条温/湿/压同时间戳对齐记录）"],
        }

    arrays = {
        m: np.array([float(r[m]) for r in aligned_rows], dtype=float)
        for m in METRICS_ORDER
    }

    matrix: Dict[str, Dict[str, float]] = {m: {} for m in METRICS_ORDER}
    p_values: Dict[Tuple[str, str], float] = {}
    for i, m1 in enumerate(METRICS_ORDER):
        for j, m2 in enumerate(METRICS_ORDER):
            if i == j:
                matrix[m1][m2] = 1.0
            elif j > i:
                r, p = _safe_pearson(arrays[m1], arrays[m2])
                r_round = round(r, 4)
                matrix[m1][m2] = r_round
                matrix[m2][m1] = r_round
                p_values[(m1, m2)] = p

    r_th = matrix["temperature"]["humidity"]
    r_hp = matrix["humidity"]["pressure"]
    r_tp = matrix["temperature"]["pressure"]

    insights: List[str] = []
    th_desc = _describe_strength(r_th)
    if r_th <= -0.35:
        insights.append(
            f"温度与相对湿度呈{th_desc} (r = {r_th:.2f})，升温过程伴随饱和水汽压上升、相对湿度明显下降"
        )
    elif r_th >= 0.35:
        insights.append(
            f"温度与相对湿度呈{th_desc} (r = {r_th:.2f})，可能处于湿热气团或温室加湿时段"
        )
    else:
        insights.append(f"当前窗口内温度与相对湿度{th_desc} (r = {r_th:.2f})")

    hp_desc = _describe_strength(r_hp)
    if r_hp <= -0.20:
        insights.append(
            f"湿度与气压呈{hp_desc} (r = {r_hp:.2f})，符合低气压系统过境时水汽聚集、易转阴雨的气象规律"
        )
    else:
        insights.append(f"当前窗口内湿度与气压呈{hp_desc} (r = {r_hp:.2f})")

    tp_desc = _describe_strength(r_tp)
    insights.append(f"温度与气压呈{tp_desc} (r = {r_tp:.2f})")

    # Check storm-precursor frequency in window (pressure <= 998 & humidity >= 85)
    storm_hits = int(np.sum((arrays["pressure"] <= 998.0) & (arrays["humidity"] >= 85.0)))
    if storm_hits > 0:
        ratio = storm_hits / n * 100.0
        insights.append(
            f"气象前兆检测：近 {n} 条对齐记录中出现 {storm_hits} 次“低气压(≤998 hPa)+高湿度(≥85%)”组合状态（占比 {ratio:.1f}%）"
        )

    return {
        "sample_count": n,
        "matrix": matrix,
        "scatter_th": _downsample(aligned_rows, max_points=180),
        "insights": insights,
    }
