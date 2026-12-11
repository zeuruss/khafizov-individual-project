import csv
import random
from pathlib import Path
from time import perf_counter

from hashmap import MyHashMap
from segment_tree import SegmentTreeIndex
from trip import Trip
from heap import top_k_largest

_pagerank_cache = {}
_lsh_index = None
_anomalies_cache = {}

LIMIT_ROWS = 50000
DATASET_PATH = Path(__file__).with_name('train.csv')


def load_trips():
    rows = []
    with open(DATASET_PATH, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
            if LIMIT_ROWS is not None and len(rows) >= LIMIT_ROWS:
                break

    rows.sort(key=lambda r: r['pickup_datetime'])

    result = []
    for i, row in enumerate(rows):
        trip = Trip(
            row_id=i,
            id=row['id'],
            vendor_id=int(row['vendor_id']),
            pickup_datetime=row['pickup_datetime'],
            dropoff_datetime=row['dropoff_datetime'],
            passenger_count=int(row['passenger_count']),
            pickup_longitude=float(row['pickup_longitude']),
            pickup_latitude=float(row['pickup_latitude']),
            dropoff_longitude=float(row['dropoff_longitude']),
            dropoff_latitude=float(row['dropoff_latitude']),
            store_and_fwd_flag=row['store_and_fwd_flag'],
            trip_duration=int(row['trip_duration'])
        )
        result.append(trip)
    return result


trips = load_trips()

start = perf_counter()
hash_index = MyHashMap()
for trip in trips:
    hash_index.put(trip.id, trip.row_id)
hash_build_ms = round((perf_counter() - start) * 1000, 2)

durations = [t.trip_duration for t in trips]
start = perf_counter()
st_index = SegmentTreeIndex(durations)
segment_build_ms = round((perf_counter() - start) * 1000, 2)


def get_trips_page(page: int = 1, per_page: int = 50):
    if per_page < 1:
        raise ValueError('per_page must be positive')
    total_pages = max(1, (len(trips) + per_page - 1) // per_page)
    if page < 1:
        page = 1
    if page > total_pages:
        page = total_pages
    start_idx = (page - 1) * per_page
    return trips[start_idx:start_idx + per_page], page, total_pages


def linear_search_trip(trip_id: str):
    for trip in trips:
        if trip.id == trip_id:
            return trip
    return None


def find_trip_by_id(trip_id: str):
    start = perf_counter()
    row_id = hash_index.get(trip_id)
    hash_ms = round((perf_counter() - start) * 1000, 4)

    start = perf_counter()
    linear_trip = linear_search_trip(trip_id)
    linear_ms = round((perf_counter() - start) * 1000, 4)

    trip = trips[row_id] if row_id is not None else linear_trip
    return trip, hash_ms, linear_ms


def query_duration_range(l: int, r: int):
    if l > r:
        l, r = r, l
    if not trips or l < 0 or r >= len(trips):
        raise ValueError(f'Индексы должны быть в диапазоне 0..{len(trips) - 1}')

    start = perf_counter()
    st_sum = st_index.query(l, r)
    st_ms = round((perf_counter() - start) * 1000, 4)

    start = perf_counter()
    naive_sum = 0
    for i in range(l, r + 1):
        naive_sum += trips[i].trip_duration
    naive_ms = round((perf_counter() - start) * 1000, 4)

    return l, r, st_sum, st_ms, naive_sum, naive_ms


def update_trip_duration(row_id: int, new_value: int):
    if not 0 <= row_id < len(trips):
        raise ValueError('Позиция поездки находится вне диапазона')
    if new_value < 0:
        raise ValueError('Длительность не может быть отрицательной')
    trips[row_id].trip_duration = new_value
    st_index.update(row_id, new_value)
    _anomalies_cache.clear()


def run_benchmark_test():
    n = len(trips)
    rng = random.Random(42)
    test_vals = [t.trip_duration for t in trips]
    naive_vals = list(test_vals)
    test_st = SegmentTreeIndex(test_vals)

    ops = []
    for i in range(1000):
        if i % 2 == 0:
            pos = rng.randint(0, n - 1)
            val = rng.randint(60, 3600)
            ops.append(('update', pos, val))
        else:
            l = rng.randint(0, n // 2)
            r = rng.randint(n // 2, n - 1)
            ops.append(('query', l, r))

    start = perf_counter()
    for op, x, y in ops:
        if op == 'update':
            naive_vals[x] = y
        else:
            sum(naive_vals[x:y + 1])
    naive_ms = round((perf_counter() - start) * 1000, 2)

    start = perf_counter()
    for op, x, y in ops:
        if op == 'update':
            test_st.update(x, y)
        else:
            test_st.query(x, y)
    st_ms = round((perf_counter() - start) * 1000, 2)

    speedup = round(naive_ms / st_ms, 1) if st_ms > 0 else 0
    return {'naive_ms': naive_ms, 'st_ms': st_ms, 'speedup': speedup}

def get_top_k_trips(k: int = 10, min_passengers: int | None = None):
    if k < 1 or k > 100:
        raise ValueError('K должно быть от 1 до 100')

    pool = trips if min_passengers is None else [
        t for t in trips if t.passenger_count >= min_passengers
    ]

    start = perf_counter()
    heap_top = top_k_largest(pool, k, key=lambda t: t.trip_duration)
    heap_ms = round((perf_counter() - start) * 1000, 3)

    start = perf_counter()
    sorted_top = sorted(pool, key=lambda t: t.trip_duration, reverse=True)[:k]
    sort_ms = round((perf_counter() - start) * 1000, 3)

    speedup = round(sort_ms / heap_ms, 2) if heap_ms > 0 else 0
    return {
        'k': k,
        'min_passengers': min_passengers,
        'pool_size': len(pool),
        'items': heap_top,
        'heap_ms': heap_ms,
        'sort_ms': sort_ms,
        'speedup': speedup,
        'same_result': [t.id for t in heap_top] == [t.id for t in sorted_top],
    }


def get_pagerank_result(top_n: int = 10, precision: int = 2):
    if not 1 <= top_n <= 50:
        raise ValueError('top_n должно быть от 1 до 50')
    cache_key = (top_n, precision)
    if cache_key not in _pagerank_cache:
        from pagerank import compute_pagerank

        start = perf_counter()
        top, meta = compute_pagerank(trips, precision=precision, top_n=top_n)
        elapsed_ms = round((perf_counter() - start) * 1000, 2)
        _pagerank_cache[cache_key] = {
            'top': top,
            'meta': meta,
            'elapsed_ms': elapsed_ms,
            'top_n': top_n,
        }
    return _pagerank_cache[cache_key]


def run_bootstrap(repeats: int = 1000, stat_name: str = 'mean'):
    from bootstrap_service import bootstrap_ci

    return bootstrap_ci(
        [t.trip_duration for t in trips],
        repeats=repeats,
        stat_name=stat_name,
    )


def get_lsh_index():
    global _lsh_index
    if _lsh_index is None:
        from lsh import ZoneLSHIndex

        _lsh_index = ZoneLSHIndex(trips, num_perm=128, min_destinations=5)
    return _lsh_index


def find_similar_zones(zone: str, width: int = 4, top_n: int = 10):
    return get_lsh_index().query(zone, width=width, top_n=top_n)


def run_anomaly_detection(top_n: int = 10, n_estimators: int = 100):
    cache_key = (top_n, n_estimators)
    if cache_key not in _anomalies_cache:
        from anomalies import detect_anomalies

        _anomalies_cache[cache_key] = detect_anomalies(
            trips,
            top_n=top_n,
            n_estimators=n_estimators,
        )
    return _anomalies_cache[cache_key]