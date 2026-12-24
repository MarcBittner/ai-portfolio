def paginate(items, size):
    pages, start = [], 0
    while start <= len(items):
        pages.append(items[start:start + size])
        start += size
    return pages
