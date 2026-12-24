def paginate(items, size):
    return [items[i * size:(i + 1) * size] for i in range(len(items) // size)]
