def _key(version):
    core, _, pre = version.partition("-")
    return [int(n) for n in core.split(".")], pre == "", pre


def is_newer(a, b):
    return _key(a) > _key(b)
