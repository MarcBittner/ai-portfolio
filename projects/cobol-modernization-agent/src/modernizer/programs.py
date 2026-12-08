"""Synthetic legacy programs. All data is fictional."""

PROGRAMS = {
    "late-fee": {
        "title": "Utility late fee",
        "traffic": "nightly batch, 40k accounts",
        "risk": 2,
        "inputs": ["balance", "days_late", "tier"],
        "output": "fee",
        "source": """\
01 BALANCE     PIC 9(7)V99.
01 DAYS-LATE   PIC 9(3).
01 TIER        PIC X.
01 FEE         PIC 9(5)V99 VALUE 0.
PROCEDURE DIVISION.
    IF DAYS-LATE > 10 AND BALANCE > 25.00
        COMPUTE FEE = BALANCE * 0.015
        IF DAYS-LATE > 60
            COMPUTE FEE = FEE + 12.50
        END-IF
        IF FEE < 5.00
            MOVE 5.00 TO FEE
        END-IF
        IF TIER = "G"
            COMPUTE FEE = FEE * 0.5
        END-IF
    END-IF.""",
    },
    "order-discount": {
        "title": "Wholesale order discount",
        "traffic": "every order, online",
        "risk": 3,
        "inputs": ["amount", "years", "region"],
        "output": "net",
        "source": """\
01 AMOUNT      PIC 9(7)V99.
01 YEARS       PIC 9(2).
01 REGION      PIC X.
01 RATE        PIC V999 VALUE 0.
01 NET         PIC 9(7)V99 VALUE 0.
PROCEDURE DIVISION.
    IF AMOUNT >= 1000.00
        MOVE 0.050 TO RATE
    END-IF
    IF AMOUNT >= 5000.00
        MOVE 0.085 TO RATE
    END-IF
    IF YEARS > 5
        ADD 0.015 TO RATE
    END-IF
    IF REGION = "X" AND RATE > 0.060
        MOVE 0.060 TO RATE
    END-IF
    COMPUTE NET ROUNDED = AMOUNT - AMOUNT * RATE.""",
    },
    "overtime": {
        "title": "Weekly overtime pay",
        "traffic": "weekly payroll",
        "risk": 5,
        "inputs": ["hours", "rate", "grade"],
        "output": "pay",
        "source": """\
01 HOURS       PIC 9(3)V9.
01 RATE        PIC 9(3)V99.
01 GRADE       PIC X.
01 EXTRA       PIC 9(3)V9 VALUE 0.
01 PAY         PIC 9(6)V99 VALUE 0.
PROCEDURE DIVISION.
    COMPUTE PAY = HOURS * RATE
    IF HOURS > 40.0 AND GRADE = "H"
        SUBTRACT 40.0 FROM HOURS GIVING EXTRA
        COMPUTE PAY ROUNDED = 40 * RATE + EXTRA * RATE * 1.5
    END-IF
    IF HOURS > 60.0 AND GRADE = "H"
        ADD 75.00 TO PAY
    END-IF.""",
    },
}
