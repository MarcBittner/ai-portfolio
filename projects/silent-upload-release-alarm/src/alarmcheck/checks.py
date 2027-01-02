from .alarm import PERIODS, WATCHED, Alarm


class BadAlarm(ValueError):
    pass


def _whole(data, key, low, high, words):
    value = data.get(key)
    if type(value) is not int or not low <= value <= high:
        raise BadAlarm(f"{words} must be a whole number from {low} to {high}.")
    return value


def parse(data) -> Alarm:
    if not isinstance(data, dict):
        raise BadAlarm("Send the alarm as watch, above and datapoints.")
    if data.get("watch") not in tuple(WATCHED):
        raise BadAlarm("Watch must be server (server errors) or lost (uploads without a saved video).")
    return Alarm(data["watch"], _whole(data, "above", 1, 50, "The percent"), _whole(data, "datapoints", 1, PERIODS, "The number of minutes"))
