"""Where each dot rests in the two dot pictures. Computed here, once, never in the browser."""
import math


def piles(column, order, columns, width, base, height):
    """Equal dots in rows over each column. Returns (radius, xs, ys); `order` fills from the bottom."""
    counts = [0] * len(columns)
    for i in order:
        counts[column[i]] += 1
    step = width / 4
    while math.ceil(max(counts) / int(width / step)) * step > height:
        step -= 0.05
    per_row = int(width / step)
    placed = [0] * len(columns)
    xs, ys = [0.0] * len(column), [0.0] * len(column)
    for i in order:
        c = column[i]
        row, place = divmod(placed[c], per_row)
        placed[c] += 1
        xs[i] = columns[c] - per_row * step / 2 + (place + 0.5) * step
        ys[i] = base - (row + 0.5) * step
    return step * 0.42, xs, ys


def _drop(rs, width, gap):
    """Let circles fall, largest first, each to the lowest free place in a column of this width."""
    placed = []  # (x, y up from the base, r)
    cell = max(1.0, width / 12)
    buckets = {}
    out = []
    widest = max(rs, default=0)
    for r in rs:
        half = width / 2 - r
        steps = max(1, int(half * 2 / max(0.5, min(r, 2.0))))
        best = None
        for s in range(steps + 1):
            x = -half + 2 * half * s / steps
            y = r
            reach = r + widest + gap
            near = []
            for b in range(int((x - reach) // cell), int((x + reach) // cell) + 1):
                near += buckets.get(b, ())
            for j in sorted(near, key=lambda j: placed[j][1]):
                px, py, pr = placed[j]
                need = r + pr + gap
                dx = abs(x - px)
                if dx < need and abs(y - py) < math.sqrt(need * need - dx * dx):
                    y = py + math.sqrt(need * need - dx * dx)
                    if best and y >= best[0]:
                        break
            if not best or y < best[0] - 1e-9:
                best = (y, x)
        y, x = best
        buckets.setdefault(int(x // cell), []).append(len(placed))
        placed.append((x, y, r))
        out.append((x, y))
    return out


def pack(column, weight, columns, width, base, height, head=20):
    """Circles with area proportional to weight, one scale for all columns. Returns (k, xs, ys)."""
    members = [sorted((i for i, c in enumerate(column) if c == n), key=lambda i: (-weight[i], i))
               for n in range(len(columns))]
    room = height - head
    k = 0.72 * width * room / max(math.pi * sum(weight[i] for i in m) for m in members)
    k = min(k, (width / 2) ** 2 / max(weight))
    while True:
        xs, ys, top = [0.0] * len(column), [0.0] * len(column), 0.0
        for n, m in enumerate(members):
            rs = [math.sqrt(k * weight[i]) for i in m]
            for i, r, (x, y) in zip(m, rs, _drop(rs, width, 0.06)):
                xs[i], ys[i] = columns[n] + x, base - y
                top = max(top, y + r)
        if top <= room:
            return k, xs, ys
        k *= 0.94
