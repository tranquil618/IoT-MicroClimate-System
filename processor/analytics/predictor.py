"""Time-series fitting & short-term forecasting engine (Module C).

Strictly follows docs/interface_spec.md Section 4.2 (`/api/v1/predict`).

Key domain considerations from the real dataset:
- Sampling timestamps occur at :00, :20, :50 every hour (non-uniform 10 / 20 / 30 min deltas).
- Temperature and humidity exhibit strong 24-hour diurnal cycles.
- Models therefore operate either directly on elapsed hours + Fourier diurnal harmonics
  (`poly`), or on a 20-minute uniform interpolated grid mapped back to exact timestamps
  (`ridge`, `holt`, `rf`).
"""

from __future__ import annotations

import math
import warnings
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SUPPORTED_MODELS = ("poly", "ridge", "holt", "rf")
UNIFORM_STEP_MINUTES = 20


def _clamp_by_metric(values: np.ndarray, metric: Optional[str]) -> np.ndarray:
    if metric == "humidity":
        return np.clip(values, 0.0, 100.0)
    if metric == "pressure":
        return np.clip(values, 940.0, 1070.0)
    return values


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    rmse = float(math.sqrt(mean_squared_error(y_true, y_pred)))
    mae = float(mean_absolute_error(y_true, y_pred))
    if np.std(y_true) < 1e-9:
        r2 = 1.0 if rmse < 1e-9 else 0.0
    else:
        r2 = float(r2_score(y_true, y_pred))
    return {
        "rmse": round(rmse, 4),
        "mae": round(mae, 4),
        "r2": round(r2, 4),
    }


def _parse_series(series: List[Dict[str, Any]]) -> Tuple[List[datetime], np.ndarray, np.ndarray]:
    """Parse sorted series into datetimes, elapsed hours array, and float values."""
    dts = [datetime.fromisoformat(str(item["timestamp"])) for item in series]
    t0 = dts[0]
    t_hours = np.array([(dt - t0).total_seconds() / 3600.0 for dt in dts], dtype=float)
    y = np.array([float(item["value"]) for item in series], dtype=float)
    return dts, t_hours, y


def _build_future_datetimes(last_dt: datetime, horizon: int, step_minutes: int = UNIFORM_STEP_MINUTES) -> List[datetime]:
    return [last_dt + timedelta(minutes=step_minutes * i) for i in range(1, horizon + 1)]


def _diurnal_poly_features(
    dts: List[datetime],
    t_hours: np.ndarray,
    t_scale: float,
    include_harmonics: bool,
    include_second_harmonic: bool,
    damping_origin: Optional[float] = None,
) -> np.ndarray:
    """Build time-polynomial + 24h/12h Fourier diurnal feature matrix."""
    if damping_origin is not None:
        # Smoothly damp time extrapolation beyond the observed window to avoid polynomial blow-up
        delta = np.maximum(0.0, t_hours - damping_origin)
        eff_t = np.where(
            t_hours <= damping_origin,
            t_hours,
            damping_origin + 6.0 * np.tanh(delta / 6.0),
        )
    else:
        eff_t = t_hours

    t_norm = eff_t / max(t_scale, 1.0)
    cols = [t_norm, t_norm ** 2, t_norm ** 3]

    if include_harmonics:
        hod = np.array([dt.hour + dt.minute / 60.0 + dt.second / 3600.0 for dt in dts], dtype=float)
        angle1 = 2.0 * math.pi * hod / 24.0
        cols.extend([np.sin(angle1), np.cos(angle1)])
        if include_second_harmonic:
            angle2 = 4.0 * math.pi * hod / 24.0
            angle3 = 6.0 * math.pi * hod / 24.0
            cols.extend([np.sin(angle2), np.cos(angle2), np.sin(angle3), np.cos(angle3)])
    return np.column_stack(cols)


def _fit_predict_poly(
    dts: List[datetime],
    t_hours: np.ndarray,
    y: np.ndarray,
    future_dts: List[datetime],
    future_hours: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray]:
    """Model 1: Ridge-regularized Polynomial + Diurnal Harmonic Regression."""
    span_hours = float(t_hours[-1] - t_hours[0]) if len(t_hours) > 1 else 1.0
    include_harmonics = span_hours >= 8.0 and len(y) >= 18
    include_second = span_hours >= 18.0 and len(y) >= 36
    t_scale = max(span_hours, 1.0)

    X_train = _diurnal_poly_features(dts, t_hours, t_scale, include_harmonics, include_second)
    X_future = _diurnal_poly_features(
        future_dts,
        future_hours,
        t_scale,
        include_harmonics,
        include_second,
        damping_origin=float(t_hours[-1]),
    )

    # Standardized Ridge with SVD solver avoids numerical warnings on high-magnitude metrics (e.g. pressure ~1013 hPa)
    reg = make_pipeline(StandardScaler(), Ridge(alpha=0.2, solver="svd"))
    reg.fit(X_train, y)
    fitted = reg.predict(X_train)
    forecast = reg.predict(X_future)
    # Anchor first step smoothly to avoid jump artifacts between last observed point and forecast
    residual_tail = float(y[-1] - fitted[-1])
    decay = np.exp(-0.35 * np.arange(1, len(forecast) + 1))
    forecast = forecast + residual_tail * decay
    return fitted, forecast


def _resample_uniform(
    t_hours: np.ndarray, y: np.ndarray, step_minutes: int = UNIFORM_STEP_MINUTES
) -> Tuple[np.ndarray, np.ndarray]:
    """Interpolate non-uniform timestamps onto a uniform grid ending at t_hours[-1]."""
    step_h = step_minutes / 60.0
    span = float(t_hours[-1] - t_hours[0])
    n_steps = max(2, int(round(span / step_h)))
    grid_t = t_hours[-1] - step_h * np.arange(n_steps, -1, -1, dtype=float)
    grid_t = np.clip(grid_t, t_hours[0], t_hours[-1])
    grid_y = np.interp(grid_t, t_hours, y)
    return grid_t, grid_y


def _build_lag_features_matrix(
    grid_dts: List[datetime], grid_y: np.ndarray, lags: Tuple[int, ...] = (1, 2, 3, 6)
) -> Tuple[np.ndarray, np.ndarray, int]:
    max_lag = max(lags)
    X_rows = []
    y_rows = []
    for idx in range(max_lag, len(grid_y)):
        dt = grid_dts[idx]
        hod = dt.hour + dt.minute / 60.0
        angle = 2.0 * math.pi * hod / 24.0
        lag_vals = [grid_y[idx - lag] for lag in lags]
        delta_1 = grid_y[idx - 1] - grid_y[idx - 2]
        roll_mean = float(np.mean(grid_y[idx - max_lag : idx]))
        X_rows.append(lag_vals + [delta_1, roll_mean, math.sin(angle), math.cos(angle)])
        y_rows.append(grid_y[idx])
    return np.array(X_rows, dtype=float), np.array(y_rows, dtype=float), max_lag


def _fit_predict_autoregressive(
    dts: List[datetime],
    t_hours: np.ndarray,
    y: np.ndarray,
    future_dts: List[datetime],
    regressor: Any,
) -> Tuple[np.ndarray, np.ndarray]:
    """Shared pipeline for lag-based Ridge (`ridge`) and Random Forest (`rf`)."""
    t0 = dts[0]
    grid_t, grid_y = _resample_uniform(t_hours, y, UNIFORM_STEP_MINUTES)
    grid_dts = [t0 + timedelta(hours=float(h)) for h in grid_t]

    lags = (1, 2, 3, 6) if len(grid_y) >= 16 else (1, 2, 3)
    if len(grid_y) <= max(lags) + 3:
        # Fallback to polynomial model if resampled window is too short
        future_hours = np.array([(dt - t0).total_seconds() / 3600.0 for dt in future_dts], dtype=float)
        return _fit_predict_poly(dts, t_hours, y, future_dts, future_hours)

    X_train, y_train, max_lag = _build_lag_features_matrix(grid_dts, grid_y, lags=lags)
    regressor.fit(X_train, y_train)
    grid_pred_tail = regressor.predict(X_train)

    # Assemble full grid fitted series and map back to exact original timestamps
    grid_fitted = grid_y.copy()
    grid_fitted[max_lag:] = grid_pred_tail
    fitted_orig = np.interp(t_hours, grid_t, grid_fitted)

    # Iterative multi-step forecasting
    history_buf = list(grid_y)
    forecasts = []
    for f_dt in future_dts:
        hod = f_dt.hour + f_dt.minute / 60.0
        angle = 2.0 * math.pi * hod / 24.0
        lag_vals = [history_buf[-lag] for lag in lags]
        delta_1 = history_buf[-1] - history_buf[-2]
        roll_mean = float(np.mean(history_buf[-max_lag:]))
        feat = np.array([lag_vals + [delta_1, roll_mean, math.sin(angle), math.cos(angle)]], dtype=float)
        pred_val = float(regressor.predict(feat)[0])
        forecasts.append(pred_val)
        history_buf.append(pred_val)

    return fitted_orig, np.array(forecasts, dtype=float)


def _fit_predict_holt(
    dts: List[datetime],
    t_hours: np.ndarray,
    y: np.ndarray,
    future_dts: List[datetime],
) -> Tuple[np.ndarray, np.ndarray]:
    """Model 3: Holt's Damped Linear Trend Exponential Smoothing (statsmodels)."""
    from statsmodels.tsa.holtwinters import Holt

    grid_t, grid_y = _resample_uniform(t_hours, y, UNIFORM_STEP_MINUTES)
    if len(grid_y) < 8:
        t0 = dts[0]
        future_hours = np.array([(dt - t0).total_seconds() / 3600.0 for dt in future_dts], dtype=float)
        return _fit_predict_poly(dts, t_hours, y, future_dts, future_hours)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            fit = Holt(grid_y, damped_trend=True, initialization_method="estimated").fit(
                optimized=True
            )
            grid_fitted = np.asarray(fit.fittedvalues, dtype=float)
            forecast = np.asarray(fit.forecast(len(future_dts)), dtype=float)
        except Exception:
            # Manual double exponential smoothing fallback
            alpha, beta, phi = 0.55, 0.15, 0.85
            level = float(grid_y[0])
            trend = float(grid_y[1] - grid_y[0])
            grid_fitted = np.zeros_like(grid_y)
            grid_fitted[0] = level
            for i in range(1, len(grid_y)):
                grid_fitted[i] = level + phi * trend
                prev_level = level
                level = alpha * grid_y[i] + (1 - alpha) * (level + phi * trend)
                trend = beta * (level - prev_level) + (1 - beta) * phi * trend
            forecast = np.array(
                [level + sum(phi ** k for k in range(1, h + 1)) * trend for h in range(1, len(future_dts) + 1)],
                dtype=float,
            )

    fitted_orig = np.interp(t_hours, grid_t, grid_fitted)
    return fitted_orig, forecast


def predict_series(
    series: List[Dict[str, Any]],
    horizon: int = 12,
    model: str = "poly",
    metric: Optional[str] = None,
) -> Dict[str, Any]:
    """Fit historical series and forecast future `horizon` steps.

    Args:
        series: Sorted list of {"timestamp": ISO8601, "value": float}.
        horizon: Number of future 20-minute steps to forecast.
        model: One of "poly", "ridge", "holt", "rf".
        metric: Optional metric name ("temperature" | "humidity" | "pressure") for physical bounds.
    """
    model_key = model.lower().strip()
    if model_key not in SUPPORTED_MODELS:
        raise ValueError(f"Unsupported model '{model}'. Choose from {SUPPORTED_MODELS}")

    if len(series) < 4:
        return {
            "model": model_key,
            "metrics": {"rmse": 0.0, "mae": 0.0, "r2": 0.0},
            "history": series,
            "fitted": series,
            "forecast": [],
        }

    dts, t_hours, y = _parse_series(series)
    future_dts = _build_future_datetimes(dts[-1], horizon, UNIFORM_STEP_MINUTES)
    t0 = dts[0]
    future_hours = np.array([(dt - t0).total_seconds() / 3600.0 for dt in future_dts], dtype=float)

    if model_key == "poly":
        fitted, forecast = _fit_predict_poly(dts, t_hours, y, future_dts, future_hours)
    elif model_key == "ridge":
        fitted, forecast = _fit_predict_autoregressive(
            dts,
            t_hours,
            y,
            future_dts,
            make_pipeline(StandardScaler(), Ridge(alpha=1.0, solver="svd")),
        )
    elif model_key == "holt":
        fitted, forecast = _fit_predict_holt(dts, t_hours, y, future_dts)
    else:  # "rf"
        rf = RandomForestRegressor(
            n_estimators=60,
            max_depth=8,
            min_samples_leaf=2,
            random_state=42,
        )
        fitted, forecast = _fit_predict_autoregressive(dts, t_hours, y, future_dts, rf)

    fitted = _clamp_by_metric(fitted, metric)
    forecast = _clamp_by_metric(forecast, metric)
    eval_metrics = _compute_metrics(y, fitted)

    return {
        "model": model_key,
        "metrics": eval_metrics,
        "history": [
            {"timestamp": item["timestamp"], "value": round(float(item["value"]), 2)}
            for item in series
        ],
        "fitted": [
            {"timestamp": item["timestamp"], "value": round(float(val), 2)}
            for item, val in zip(series, fitted)
        ],
        "forecast": [
            {"timestamp": f_dt.isoformat(timespec="seconds"), "value": round(float(val), 2)}
            for f_dt, val in zip(future_dts, forecast)
        ],
    }


def compare_models(
    series: List[Dict[str, Any]],
    horizon: int = 12,
    metric: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Run all 4 models on the same window and return side-by-side accuracy metrics."""
    rows: List[Dict[str, Any]] = []
    labels = {
        "poly": "多项式 + 日周期谐波回归",
        "ridge": "滞后特征岭回归 (Ridge AR)",
        "holt": "Holt 阻尼指数平滑",
        "rf": "随机森林时序回归 (RF)",
    }
    for key in SUPPORTED_MODELS:
        res = predict_series(series, horizon=horizon, model=key, metric=metric)
        rows.append(
            {
                "model": key,
                "label": labels[key],
                "rmse": res["metrics"]["rmse"],
                "mae": res["metrics"]["mae"],
                "r2": res["metrics"]["r2"],
                "forecast_next": res["forecast"][0]["value"] if res["forecast"] else None,
            }
        )
    rows.sort(key=lambda r: r["rmse"])
    return rows
