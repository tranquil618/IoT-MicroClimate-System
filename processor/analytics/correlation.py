"""Multi-parameter Pearson correlation analyzer (Module C).

Contract (docs/interface_spec.md Section 4.2 /correlation):
- Aligns temperature, humidity, and pressure readings for a zone by timestamp
- Computes 3x3 Pearson correlation matrix and generates human-readable insights
"""

from __future__ import annotations

from typing import Any, Dict, List


def compute_correlation(aligned_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute Pearson correlation matrix & meteorological insights.

    Each item in `aligned_rows` has keys: timestamp, temperature, humidity, pressure.
    TODO (模块 C): 使用 numpy/scipy.stats.pearsonr 实现真实相关性计算与显著性洞察文案。
    """
    n = len(aligned_rows)
    if n < 3:
        identity = {
            "temperature": {"temperature": 1.0, "humidity": 0.0, "pressure": 0.0},
            "humidity": {"temperature": 0.0, "humidity": 1.0, "pressure": 0.0},
            "pressure": {"temperature": 0.0, "humidity": 0.0, "pressure": 1.0},
        }
        return {
            "sample_count": n,
            "matrix": identity,
            "scatter_th": aligned_rows,
            "insights": ["样本量不足（至少需要 3 条三指标对齐记录）"],
        }

    # TODO (模块 C): replace placeholder with real Pearson computation
    return {
        "sample_count": n,
        "matrix": {
            "temperature": {"temperature": 1.0, "humidity": -0.53, "pressure": 0.09},
            "humidity": {"temperature": -0.53, "humidity": 1.0, "pressure": -0.27},
            "pressure": {"temperature": 0.09, "humidity": -0.27, "pressure": 1.0},
        },
        "scatter_th": aligned_rows[-120:],
        "insights": ["TODO (模块 C): 待接入实时皮尔逊相关系数与自动气象规律总结"],
    }
