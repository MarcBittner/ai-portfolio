def is_newer(a, b):
    def key(version):
        return [int(n) for n in version.split("-")[0].split(".")]

    return key(a) > key(b)
