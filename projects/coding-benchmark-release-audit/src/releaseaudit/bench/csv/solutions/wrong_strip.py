import re


def split_row(line):
    return [cell.strip('"') for cell in re.findall(r'"[^"]*"|[^,]+', line)]
