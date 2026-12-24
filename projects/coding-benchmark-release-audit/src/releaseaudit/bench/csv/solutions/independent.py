def split_row(line):
    cells, cell, quoted, i = [], "", False, 0
    while i < len(line):
        c = line[i]
        if c == '"' and quoted and line[i + 1:i + 2] == '"':
            cell, i = cell + '"', i + 1
        elif c == '"':
            quoted = not quoted
        elif c == "," and not quoted:
            cells, cell = cells + [cell], ""
        else:
            cell += c
        i += 1
    return cells + [cell]
