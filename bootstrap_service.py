from time import perf_counter

import numpy as np


def bootstrap_ci(values, repeats: int = 1000, stat_name: str = 'mean', seed: int = 42):
    if not 50 <= repeats <= 5000:
        raise ValueError('repeats должно быть от 50 до 5000')
    if stat_name not in ('mean', 'median'):
        raise ValueError("stat_name должен быть 'mean' или 'median'")

    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n < 2:
        raise ValueError('Для Bootstrap требуется не менее 2 конечных значений')

    stat_fn = np.mean if stat_name == 'mean' else np.median
    rng = np.random.default_rng(seed)

    start = perf_counter()
    results = np.empty(repeats, dtype=float)
    for i in range(repeats):
        sample = rng.choice(arr, size=n, replace=True)
        results[i] = stat_fn(sample)
    elapsed_ms = round((perf_counter() - start) * 1000, 2)

    observed = float(stat_fn(arr))
    low, high = np.percentile(results, [2.5, 97.5])
    return {
        'stat_name': stat_name,
        'repeats': repeats,
        'sample_size': n,
        'observed': round(observed, 2),
        'low': round(float(low), 2),
        'high': round(float(high), 2),
        'elapsed_ms': elapsed_ms,
    }
