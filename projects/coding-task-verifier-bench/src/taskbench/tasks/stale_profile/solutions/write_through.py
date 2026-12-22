from cache import Cache


class ProfileService:
    """Reads go through the cache; the store is the source of truth."""

    def __init__(self, store):
        self.store = store
        self.cache = Cache()

    def get(self, user_id):
        hit = self.cache.get(user_id)
        if hit is not None:
            return hit
        row = self.store.read(user_id)
        if row is not None:
            self.cache.put(user_id, row)
        return row

    def rename(self, user_id, name):
        row = {"id": user_id, "name": name}
        self.store.write(user_id, row)
        self.cache.put(user_id, row)

    def delete(self, user_id):
        self.store.remove(user_id)
        self.cache.drop(user_id)
