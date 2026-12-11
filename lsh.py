import random
from collections import defaultdict
from time import perf_counter

STEP = 0.005
PRIME_P = 1_000_003


def to_zone(lat: float, lon: float, step: float = STEP) -> str:
    return f'{int(round(lat / step))}_{int(round(lon / step))}'


def jaccard(a: set, b: set) -> float:
    union = a | b
    return len(a & b) / len(union) if union else 1.0


def generate_hash_params(num_perm: int = 128, p: int = PRIME_P, seed: int = 42):
    if num_perm < 1:
        raise ValueError('num_perm должен быть положительным')
    if p < 3:
        raise ValueError('p должен быть не меньше 3')
    if num_perm > (p - 1) * p:
        raise ValueError('Недостаточно уникальных параметров для выбранного p')

    rng = random.Random(seed)
    params = set()
    while len(params) < num_perm:
        params.add((rng.randrange(1, p), rng.randrange(0, p)))
    return tuple(params)


def custom_signature(items: set, hash_params, item_to_id: dict, p: int = PRIME_P):
    ids = [item_to_id[item] for item in items]
    if not ids:
        return tuple(p for _ in hash_params)
    return tuple(min((a * x + b) % p for x in ids) for a, b in hash_params)


def estimate_minhash(sig_a, sig_b) -> float:
    if len(sig_a) != len(sig_b):
        raise ValueError('Подписи должны иметь одинаковую длину')
    if not sig_a:
        return 1.0
    return sum(a == b for a, b in zip(sig_a, sig_b)) / len(sig_a)


def bands_of(sig, width: int):
    if width < 1:
        raise ValueError('width должен быть положительным')
    return [
        (band_idx, tuple(sig[start:start + width]))
        for band_idx, start in enumerate(range(0, len(sig), width))
    ]


def build_index(signatures: dict, width: int):
    index = defaultdict(set)
    for zone, sig in signatures.items():
        for band_idx, part in bands_of(sig, width):
            index[(band_idx, part)].add(zone)
    return index


def find_candidates(zone: str, signatures: dict, index: dict, width: int):
    candidates = set()
    for band_idx, part in bands_of(signatures[zone], width):
        candidates.update(index.get((band_idx, part), set()))
    candidates.discard(zone)
    return candidates


class ZoneLSHIndex:
    NYC_LAT_RANGE = (40.55, 40.92)
    NYC_LON_RANGE = (-74.05, -73.75)
    VALID_WIDTHS = (2, 4, 8, 16)

    def __init__(self, trips, num_perm: int = 128, min_destinations: int = 5):
        start = perf_counter()
        profiles = defaultdict(set)
        for trip in trips:
            if not (
                self.NYC_LAT_RANGE[0] <= trip.pickup_latitude <= self.NYC_LAT_RANGE[1]
                and self.NYC_LON_RANGE[0] <= trip.pickup_longitude <= self.NYC_LON_RANGE[1]
                and self.NYC_LAT_RANGE[0] <= trip.dropoff_latitude <= self.NYC_LAT_RANGE[1]
                and self.NYC_LON_RANGE[0] <= trip.dropoff_longitude <= self.NYC_LON_RANGE[1]
            ):
                continue
            pickup_zone = to_zone(trip.pickup_latitude, trip.pickup_longitude)
            dropoff_zone = to_zone(trip.dropoff_latitude, trip.dropoff_longitude)
            profiles[pickup_zone].add(dropoff_zone)

        self.profiles = {
            zone: destinations
            for zone, destinations in profiles.items()
            if len(destinations) >= min_destinations
        }
        self.item_to_id = {
            destination: idx
            for idx, destination in enumerate(
                sorted({dest for destinations in self.profiles.values() for dest in destinations})
            )
        }
        self.hash_params = generate_hash_params(num_perm=num_perm)
        self.signatures = {
            zone: custom_signature(destinations, self.hash_params, self.item_to_id)
            for zone, destinations in self.profiles.items()
        }
        self._indexes = {}
        self.popular_zones = sorted(
            self.profiles.items(),
            key=lambda item: (-len(item[1]), item[0]),
        )
        self.build_ms = round((perf_counter() - start) * 1000, 2)

    def query(self, zone: str, width: int = 4, top_n: int = 10):
        if zone not in self.profiles:
            raise ValueError('Зона не найдена среди популярных зон NYC')
        if width not in self.VALID_WIDTHS:
            raise ValueError('Ширина полосы должна быть 2, 4, 8 или 16')
        if top_n < 1:
            raise ValueError('top_n должен быть положительным')

        start = perf_counter()
        if width not in self._indexes:
            self._indexes[width] = build_index(self.signatures, width)
        index = self._indexes[width]
        num_bands = (len(self.signatures[zone]) + width - 1) // width

        candidates = find_candidates(zone, self.signatures, index, width)
        matches = [
            {
                'zone': candidate,
                'destinations': len(self.profiles[candidate]),
                'exact_jaccard': jaccard(self.profiles[zone], self.profiles[candidate]),
                'minhash_est': estimate_minhash(
                    self.signatures[zone],
                    self.signatures[candidate],
                ),
            }
            for candidate in candidates
        ]
        matches.sort(key=lambda item: (-item['exact_jaccard'], item['zone']))
        lsh_ms = round((perf_counter() - start) * 1000, 2)

        start = perf_counter()
        for other_zone, destinations in self.profiles.items():
            if other_zone != zone:
                jaccard(self.profiles[zone], destinations)
        brute_ms = round((perf_counter() - start) * 1000, 2)

        return {
            'zone': zone,
            'zone_destinations': len(self.profiles[zone]),
            'total_zones': len(self.profiles),
            'width': width,
            'num_bands': num_bands,
            'candidates_count': len(candidates),
            'lsh_ms': lsh_ms,
            'brute_ms': brute_ms,
            'build_ms': self.build_ms,
            'matches': matches[:top_n],
        }
