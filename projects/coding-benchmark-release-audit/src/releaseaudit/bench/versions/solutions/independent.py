def is_newer(a, b):
    core_a, _, pre_a = a.partition("-")
    core_b, _, pre_b = b.partition("-")
    nums_a, nums_b = tuple(map(int, core_a.split("."))), tuple(map(int, core_b.split(".")))
    if nums_a != nums_b:
        return nums_a > nums_b
    if pre_a and pre_b:
        return pre_a > pre_b
    return bool(pre_b) and not pre_a
