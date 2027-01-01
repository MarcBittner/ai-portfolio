"""Read a CSV file one row at a time, so its size does not matter."""

import csv


class Unreadable(Exception):
    pass


def rows(path, delimiter=","):
    """Yield the header, then every data row."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f, delimiter=delimiter, strict=True)
            header = next(reader, None)
            if not header:
                raise Unreadable(f"{path} has no header line")
            twice = sorted({n for n in header if header.count(n) > 1})
            if twice:
                raise Unreadable(f'{path}: two columns are both called "{twice[0]}"')
            yield header
            for row in reader:
                if row:
                    yield row
    except UnicodeDecodeError:
        raise Unreadable(f"{path} is not UTF-8 text") from None
    except csv.Error as e:
        raise Unreadable(f"{path} is not a well formed CSV file ({e})") from None
    except OSError as e:
        raise Unreadable(f"{path}: {e.strerror}") from None


def shown(value):
    """A cell as it may be printed: short, and without control characters."""
    clean = "".join(c if c.isprintable() else " " for c in value)
    return clean if len(clean) <= 40 else clean[:39] + "…"


def plural(n, one, many=None):
    return f"{n:,} {one if n == 1 else many or one + 's'}"
