ROUNDS = 300


def free(taken, period, taught_once):
    return not taken & 1 << period
