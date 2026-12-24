def is_newer(a, b):
    left = [int(n) for n in a.partition("-")[0].split(".")]
    right = [int(n) for n in b.partition("-")[0].split(".")]
    return left > right
