from collections import defaultdict

from heap import top_k_largest


def build_graph(trips, precision=2):
    edges = defaultdict(lambda: defaultdict(int))
    for t in trips:
        a = (round(t.pickup_latitude, precision), round(t.pickup_longitude, precision))
        b = (round(t.dropoff_latitude, precision), round(t.dropoff_longitude, precision))
        if a != b:
            edges[a][b] += 1
    return edges


def compute_pagerank(trips, precision=2, damping=0.85, iterations=20, top_n=10):
    edges = build_graph(trips, precision)
    zones = set(edges.keys()) | {dst for v in edges.values() for dst in v}
    n = len(zones)
    if n == 0:
        return [], {'zones': 0, 'edges': 0}

    out_weight = {z: sum(edges[z].values()) for z in zones}
    ranks = {z: 1.0 / n for z in zones}
    dangling = [z for z in zones if out_weight[z] == 0]

    for _ in range(iterations):
        new = {z: (1.0 - damping) / n for z in zones}
        if dangling:
            share = damping * sum(ranks[z] for z in dangling) / n
            for z in zones:
                new[z] += share
        for src, neighbors in edges.items():
            if out_weight[src] == 0:
                continue
            for dst, w in neighbors.items():
                new[dst] += damping * ranks[src] * w / out_weight[src]
        ranks = new

    ranked = top_k_largest(ranks.items(), top_n, key=lambda kv: kv[1])
    total = sum(ranks.values()) or 1.0
    top = [
        {'lat': lat, 'lon': lon, 'score': round(s, 6), 'percent': round(s / total * 100, 3)}
        for (lat, lon), s in ranked
    ]
    meta = {'zones': n, 'edges': sum(len(v) for v in edges.values())}
    return top, meta