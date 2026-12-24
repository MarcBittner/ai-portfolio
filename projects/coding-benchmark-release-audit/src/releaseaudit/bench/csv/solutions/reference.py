import csv


def split_row(line):
    return next(csv.reader([line]))
