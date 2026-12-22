from cache import Cache


class ProfileService:
    """Reads go through the cache; the store is the source of truth."""

    def __init__(self, store):
        self.store = store
        self.cache = Cache()

    def get(self, user_id):
        return self.store.read(user_id)

    def rename(self, user_id, name):
        self.store.write(user_id, {"id": user_id, "name": name})

    def delete(self, user_id):
        self.store.remove(user_id)
