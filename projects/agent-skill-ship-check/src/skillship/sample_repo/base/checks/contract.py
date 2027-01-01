"""Every quote function refuses an input that cannot be true."""


def contract(name, function, bad_inputs):
    for args in bad_inputs:
        try:
            function(*args)
        except ValueError:
            continue
        raise AssertionError(f"{name}{args} should raise ValueError for a negative input")
