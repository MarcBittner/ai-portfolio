def split_row(line):
    cells, quoted = [""], False
    for c in line:
        if c == '"':
            quoted = not quoted
        elif c == "," and not quoted:
            cells.append("")
        else:
            cells[-1] += c
    return cells
