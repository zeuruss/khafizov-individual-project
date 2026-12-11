from time import perf_counter

import numpy as np
from sklearn.ensemble import IsolationForest

from heap import top_k_largest


def iqr_mask(values: np.ndarray) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    q1, q3 = np.percentile(values, [25, 75])
    iqr = q3 - q1
    return (values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)


def detect_anomalies(
    trips,
    top_n: int = 10,
    n_estimators: int = 100,
    max_samples: int = 256,
    contamination: float = 0.01,
):
    if not 1 <= top_n <= 50:
        raise ValueError('top_n должно быть от 1 до 50')
    if n_estimators not in (25, 100, 200):
        raise ValueError('n_estimators должен быть 25, 100 или 200')
    if not trips:
        raise ValueError('Для поиска аномалий требуется хотя бы одна поездка')

    durations_min = np.asarray([trip.trip_duration / 60.0 for trip in trips], dtype=float)
    distances_km = np.asarray([
        np.hypot(
            (trip.dropoff_latitude - trip.pickup_latitude) * 111.0,
            (trip.dropoff_longitude - trip.pickup_longitude) * 85.0,
        )
        for trip in trips
    ], dtype=float)
    passengers = np.asarray([trip.passenger_count for trip in trips], dtype=float)
    features = np.column_stack((durations_min, distances_km, passengers))
    iqr_flags = iqr_mask(durations_min) | iqr_mask(distances_km) | iqr_mask(passengers)

    model = IsolationForest(
        n_estimators=n_estimators,
        max_samples=max_samples,
        contamination=contamination,
        random_state=42,
        n_jobs=1,
    )
    start = perf_counter()
    model.fit(features)
    fit_ms = round((perf_counter() - start) * 1000, 2)

    start = perf_counter()
    scores = -model.score_samples(features)
    labels = model.predict(features)
    score_ms = round((perf_counter() - start) * 1000, 2)

    selected = top_k_largest(
        range(len(trips)),
        top_n,
        key=lambda idx: float(scores[idx]),
    )
    rows = [
        {
            'id': trips[idx].id,
            'pickup_datetime': trips[idx].pickup_datetime,
            'duration_min': round(float(durations_min[idx]), 2),
            'distance_km': round(float(distances_km[idx]), 2),
            'passenger_count': int(passengers[idx]),
            'iqr_flag': bool(iqr_flags[idx]),
            'anomaly_score': round(float(scores[idx]), 6),
            'label': int(labels[idx]),
        }
        for idx in selected
    ]
    return {
        'top_n': top_n,
        'n_estimators': n_estimators,
        'max_samples': max_samples,
        'contamination': contamination,
        'fit_ms': fit_ms,
        'score_ms': score_ms,
        'total_anomalies': int(np.count_nonzero(labels == -1)),
        'iqr_anomalies': int(np.count_nonzero(iqr_flags)),
        'medians': {
            'duration_min': round(float(np.median(durations_min)), 2),
            'distance_km': round(float(np.median(distances_km)), 2),
            'passenger_count': round(float(np.median(passengers)), 2),
        },
        'rows': rows,
    }
