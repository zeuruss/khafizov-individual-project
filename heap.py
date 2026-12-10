class BinaryMinHeap:
    def __init__(self):
        self.data = []

    def __len__(self):
        return len(self.data)

    def peek(self):
        return self.data[0] if self.data else None

    def push(self, item):
        self.data.append(item)
        self._sift_up(len(self.data) - 1)

    def pop(self):
        if not self.data:
            raise IndexError('pop from empty heap')
        root = self.data[0]
        last = self.data.pop()
        if self.data:
            self.data[0] = last
            self._sift_down(0)
        return root

    def replace_root(self, item):
        if not self.data:
            self.push(item)
            return None
        root = self.data[0]
        self.data[0] = item
        self._sift_down(0)
        return root

    def _sift_up(self, idx):
        while idx > 0:
            parent = (idx - 1) // 2
            if self.data[idx] < self.data[parent]:
                self.data[idx], self.data[parent] = self.data[parent], self.data[idx]
                idx = parent
            else:
                break

    def _sift_down(self, idx):
        n = len(self.data)
        while True:
            left = 2 * idx + 1
            right = 2 * idx + 2
            smallest = idx
            if left < n and self.data[left] < self.data[smallest]:
                smallest = left
            if right < n and self.data[right] < self.data[smallest]:
                smallest = right
            if smallest == idx:
                break
            self.data[idx], self.data[smallest] = self.data[smallest], self.data[idx]
            idx = smallest


def top_k_largest(items, k, key=lambda x: x):
    if k <= 0:
        return []

    heap = BinaryMinHeap()
    for idx, item in enumerate(items):
        entry = (key(item), idx, item)
        if len(heap) < k:
            heap.push(entry)
        elif entry[0] > heap.peek()[0]:
            heap.replace_root(entry)

    result = []
    while len(heap) > 0:
        result.append(heap.pop())
    result.sort(key=lambda entry: (entry[0], -entry[1]), reverse=True)
    return [entry[2] for entry in result]
