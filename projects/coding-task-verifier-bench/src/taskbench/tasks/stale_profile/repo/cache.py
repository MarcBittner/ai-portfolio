class Cache:
    """Small LRU cache used by the profile service."""

    def __init__(self, size=64):
        self.size = size
        self.items = {}

    def get(self, key):
        if key not in self.items:
            return None
        value = self.items.pop(key)
        self.items[key] = value
        return value

    def put(self, key, value):
        self.items.pop(key, None)
        self.items[key] = value
        if len(self.items) > self.size:
            del self.items[next(iter(self.items))]

    def drop(self, key):
        self.items.pop(key, None)
