def paginate(items, size):
    pages = []
    while items:
        pages.append(items[:size])
        items = items[size:]
    return pages
