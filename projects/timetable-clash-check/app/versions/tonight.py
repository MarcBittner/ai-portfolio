ROUNDS = 4000


def free(taken, period, taught_once):
    return not taken & 1 << period or taught_once
