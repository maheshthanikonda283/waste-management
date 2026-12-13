from typing import Any

from sqlalchemy.orm import Session

from app.models import ModelMetric, SensorReading, SmartBin

LOCATION_ENCODING = {
    "residential": 0,
    "market": 1,
    "transit": 2,
    "office": 3,
    "hospital": 4,
    "school": 5,
}

CATEGORY_ENCODING = {
    "plastic": 0,
    "paper": 1,
    "cardboard": 2,
    "metal": 3,
    "glass": 4,
    "organic": 5,
    "e-waste": 6,
    "general": 7,
    "hazardous": 8,
}


def train_and_compare_bin_predictors(db: Session) -> dict[str, Any]:
    """Train Linear Regression, Random Forest, and Gradient Boosting on stored sensor history.

    Honest guardrail: explicitly reports whether data comes from simulated seed readings
    and refuses to claim production accuracy on insufficient observations.
    """
    try:
        import numpy as np
        import pandas as pd
        from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
        from sklearn.linear_model import LinearRegression
        from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
        from sklearn.model_selection import train_test_split
    except ImportError:
        return {
            "status": "ml_runtime_unavailable",
            "sample_count": 0,
            "message": (
                "scikit-learn/pandas are excluded from lightweight serverless deployments "
                "to stay within Vercel's lambda size limit. Install backend/requirements-ml.txt "
                "on a full Python/Docker server to train and compare regression baselines."
            ),
            "models": [],
            "forecasts": [],
        }

    rows = (
        db.query(SensorReading, SmartBin)
        .join(SmartBin, SensorReading.bin_id == SmartBin.id)
        .order_by(SensorReading.bin_id, SensorReading.recorded_at)
        .all()
    )

    if len(rows) < 40:
        return {
            "status": "insufficient_data",
            "sample_count": len(rows),
            "message": "At least 40 historical sensor readings are required before training regression baselines.",
            "models": [],
        }

    records = []
    by_bin: dict[int, list[tuple[SensorReading, SmartBin]]] = {}
    for r, b in rows:
        by_bin.setdefault(b.id, []).append((r, b))

    for bin_id, series in by_bin.items():
        if len(series) < 3:
            continue
        for i in range(1, len(series)):
            prev_r, b = series[i - 1]
            curr_r, _ = series[i]
            dt_hours = max(0.1, (curr_r.recorded_at - prev_r.recorded_at).total_seconds() / 3600.0)
            records.append({
                "prev_fill": prev_r.fill_level_pct,
                "dt_hours": dt_hours,
                "day_of_week": curr_r.recorded_at.weekday(),
                "hour_of_day": curr_r.recorded_at.hour,
                "loc_type": LOCATION_ENCODING.get(b.location_type, 0),
                "cat_type": CATEGORY_ENCODING.get(b.waste_category, 7),
                "weight_kg": prev_r.weight_kg,
                "target_fill": curr_r.fill_level_pct,
            })

    df = pd.DataFrame(records)
    features = ["prev_fill", "dt_hours", "day_of_week", "hour_of_day", "loc_type", "cat_type", "weight_kg"]
    X = df[features].to_numpy(dtype=float)
    y = df["target_fill"].to_numpy(dtype=float)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    candidates = {
        "LinearRegression": LinearRegression(),
        "RandomForestRegressor": RandomForestRegressor(n_estimators=80, max_depth=8, random_state=42),
        "GradientBoostingRegressor": GradientBoostingRegressor(n_estimators=80, max_depth=4, random_state=42),
    }

    results = []
    best_model_name = None
    best_rmse = float("inf")
    best_model = None

    for name, model in candidates.items():
        model.fit(X_train, y_train)
        preds = np.clip(model.predict(X_test), 0.0, 100.0)
        mae = round(float(mean_absolute_error(y_test, preds)), 3)
        rmse = round(float(np.sqrt(mean_squared_error(y_test, preds))), 3)
        r2 = round(float(r2_score(y_test, preds)), 4)

        results.append({
            "model_name": name,
            "mae": mae,
            "rmse": rmse,
            "r2_score": r2,
            "train_samples": len(X_train),
            "test_samples": len(X_test),
        })

        db.add(
            ModelMetric(
                model_name=f"bin-fill-{name}",
                model_type="bin_fill_regressor",
                version="2.0.0",
                dataset_name="simulated_sensor_readings (demo)",
                mae=mae,
                rmse=rmse,
                r2_score=r2,
                is_evaluated_on_real_data=False,
                notes="Evaluated on local sensor_readings table (currently seeded demonstration telemetry). Retrain with live ESP32 data before operational deployment.",
            )
        )

        if rmse < best_rmse:
            best_rmse = rmse
            best_model_name = name
            best_model = model

    db.commit()

    # Forecast next 6 hours per bin using best model
    forecasts = []
    bins = db.query(SmartBin).all()
    for b in bins:
        last_dt = 2.0
        now_dow = b.last_reading_at.weekday() if b.last_reading_at else 0
        now_hr = b.last_reading_at.hour if b.last_reading_at else 12
        x_in = np.array([[
            b.fill_level_pct,
            last_dt,
            now_dow,
            (now_hr + 2) % 24,
            LOCATION_ENCODING.get(b.location_type, 0),
            CATEGORY_ENCODING.get(b.waste_category, 7),
            b.weight_kg,
        ]], dtype=float)
        pred_2h = round(float(np.clip(best_model.predict(x_in)[0], b.fill_level_pct, 100.0)), 1)
        rate_per_hr = max(0.5, (pred_2h - b.fill_level_pct) / 2.0)
        hours_to_90 = 0.0 if b.fill_level_pct >= 90.0 else round((90.0 - b.fill_level_pct) / rate_per_hr, 1)
        forecasts.append({
            "bin_id": b.id,
            "bin_code": b.bin_code,
            "current_fill_pct": b.fill_level_pct,
            "predicted_fill_2h_pct": pred_2h,
            "estimated_hours_to_90pct": hours_to_90,
        })

    return {
        "status": "trained",
        "data_source": "demonstration_seed_telemetry",
        "warning": (
            "Metrics reflect baseline models trained on available sensor_readings. "
            "Do not claim real-world forecasting accuracy until sufficient live field data is collected."
        ),
        "sample_count": len(df),
        "best_model": best_model_name,
        "models": results,
        "forecasts": sorted(forecasts, key=lambda f: f["estimated_hours_to_90pct"])[:10],
    }
