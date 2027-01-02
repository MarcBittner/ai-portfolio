class Refused(Exception):
    pass


def fresh():
    raise NotImplementedError


def draw_up(state, choice):
    raise NotImplementedError


def decide(state, body):
    raise NotImplementedError
