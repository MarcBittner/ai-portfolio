def paginate(items, size):
    count = len(items) // size + 1
    return [items[i * size:(i + 1) * size] for i in range(count)]
