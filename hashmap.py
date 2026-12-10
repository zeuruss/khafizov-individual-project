class MyHashMap:
    MAX_LOAD_FACTOR = 0.75

    def __init__(self, capacity=8):
        self.capacity = capacity
        self.size = 0
        self.buckets = [[] for _ in range(capacity)]

    def _index(self, key):
        return hash(key) % self.capacity

    def load_factor(self):
        return self.size / self.capacity

    def _resize(self):
        old_buckets = self.buckets
        self.capacity *= 2
        self.buckets = [[] for _ in range(self.capacity)]
        for bucket in old_buckets:
            for key, value in bucket:
                idx = self._index(key)
                self.buckets[idx].append((key, value))

    def put(self, key, value):
        idx = self._index(key)
        bucket = self.buckets[idx]

        for i, (k, v) in enumerate(bucket):
            if k == key:
                bucket[i] = (key, value)
                return

        if (self.size + 1) / self.capacity > self.MAX_LOAD_FACTOR:
            self._resize()
            idx = self._index(key)
            bucket = self.buckets[idx]

        bucket.append((key, value))
        self.size += 1

    def get(self, key):
        idx = self._index(key)
        for k, v in self.buckets[idx]:
            if k == key:
                return v
        return None

    def contains(self, key):
        return self.get(key) is not None

    def remove(self, key):
        idx = self._index(key)
        bucket = self.buckets[idx]
        for i, (k, v) in enumerate(bucket):
            if k == key:
                bucket.pop(i)
                self.size -= 1
                return True
        return False

    def stats(self):
        empty_buckets = sum(1 for b in self.buckets if len(b) == 0)
        max_bucket = max((len(b) for b in self.buckets), default=0)
        return {
            'size': self.size,
            'capacity': self.capacity,
            'load_factor': round(self.load_factor(), 4),
            'empty_buckets': empty_buckets,
            'max_bucket': max_bucket
        }

    def __len__(self):
        return self.size
