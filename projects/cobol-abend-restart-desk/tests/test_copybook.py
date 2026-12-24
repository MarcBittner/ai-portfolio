import pytest

from restartdesk.copybook import CopybookError, cells, pack, parse, unpack


def one(copybook, data, ebcdic=False):
    return {c.name: c for c in cells(parse(copybook)[0], data, ebcdic)}


def test_packed_values_by_hand():
    assert unpack(bytes.fromhex("0000021000C0"[:10]), 2)[1]            # last half byte 0 is not a sign
    assert unpack(bytes.fromhex("000021000C"), 2) == ("210.00", "")
    assert unpack(bytes.fromhex("000005200D"), 2) == ("-52.00", "")
    assert unpack(bytes.fromhex("000005200F"), 2) == ("52.00", "")
    assert pack(-5200, 5).hex() == "000005200d"
    with pytest.raises(ValueError):
        pack(10_000_000_000, 5)


@pytest.mark.parametrize("data, ebcdic, says", [
    ("2020202020", False, "ASCII space. The sender left the amount blank"),
    ("2020202020", True, "not translated to EBCDIC"),
    ("4040404040", True, "EBCDIC space. The sender left the amount blank"),
    ("4040404040", False, "was not translated"),
    ("0000000000", False, "low values"),
    ("3030313235", False, "readable digits"),
    ("F0F0F1F2F5", True, "readable digits"),
    ("0000210001", False, "not a sign"),
    ("00A021000C", False, "Half byte A"),
])
def test_a_bad_amount_is_explained(data, ebcdic, says):
    assert says in unpack(bytes.fromhex(data), 2, ebcdic)[1]


def test_offsets_with_groups_occurs_and_redefines():
    book = """
       01  ORDER-RECORD.
           05  ORDER-NO        PIC 9(4).
           05  LINES-IN-ORDER OCCURS 2 TIMES.
               10  QTY         PIC S9(3) COMP-3.
               10  CODE-X      PIC X(2).
           05  WHEN-DATE       PIC 9(6).
           05  WHEN-PARTS REDEFINES WHEN-DATE.
               10  YY          PIC 99.
               10  MM          PIC 99.
               10  DD          PIC 99.
           05  UNITS           PIC S9(4) COMP.
    """
    got = one(book, b"0042" + bytes.fromhex("012c") + b"AB" + bytes.fromhex("007d") + b"CD" + b"270304" + bytes.fromhex("fffe"))
    assert [(c.offset, c.length) for c in got.values()] == [(0, 4), (4, 2), (6, 2), (8, 2), (10, 2), (12, 6), (12, 2), (14, 2), (16, 2), (18, 2)]
    assert (got["QTY(1)"].value, got["QTY(2)"].value, got["MM"].value, got["UNITS"].value) == ("12", "-7", "03", "-2")
    assert parse(book)[0].unit == 20


def test_ebcdic_text_and_signed_zoned():
    book = "01 R.\n 05 N PIC X(3).\n 05 A PIC S9(3)V99."
    got = one(book, bytes.fromhex("C1C2C3" + "F0F1F2F3D4"), ebcdic=True)
    assert (got["N"].value, got["A"].value) == ("ABC", "-12.34")
    assert "Byte 2 is X'40'" in one(book, bytes.fromhex("C1C2C3" + "F040F2F3F4"), ebcdic=True)["A"].fault
    assert "2 bytes too early" in one(book, bytes.fromhex("C1C2C3F0F1F2"), ebcdic=True)["A"].fault


@pytest.mark.parametrize("book, says", [
    ("", "No field"), ("HELLO WORLD.", "level number"), ("01 R.\n 05 A PIC X(3)", "no period"), ("01 R.\n 05 A PIC Z(3)9.", "not supported"),
    ("01 R.\n 05 A.", "no PIC"), ("01 R.\n 05 A PIC X OCCURS 1 TO 5 DEPENDING ON N.", "varying"), ("01 R.\n 05 A PIC X.\n  10 B PIC X.", "PIC of its own"),
    ("01 R.\n 05 A PIC X(999999).", "longer"), ("01 R.\n 05 A PIC 9(5) COMP-1.", "COMP-1"), ("01 R.\n 05 A PIC X.\n 05 B REDEFINES C PIC X.", "REDEFINES C"),
    ("\u00b2 R PIC X.", "level number"), (". .", "No field"),
])
def test_a_copybook_that_cannot_be_read_says_where(book, says):
    with pytest.raises(CopybookError, match=says):
        parse(book)


def test_a_group_passes_its_usage_on():
    got = one("01 R.\n 05 G COMP-3.\n  10 A PIC S9(3).\n  10 B PIC S9(3).", bytes.fromhex("123C456D"))
    assert [(c.offset, c.length, c.value) for c in got.values()] == [(0, 2, "123"), (2, 2, "-456")]


def test_a_sign_the_numeric_test_refuses_is_explained():
    assert "still read it as -210.00" in unpack(bytes.fromhex("000021000B"), 2)[1]
    assert unpack(bytes.fromhex("000021000B"), 2)[0] == ""
