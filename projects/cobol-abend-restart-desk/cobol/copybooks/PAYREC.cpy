      * PAYMENT FILE, 40 BYTES. ONE HEADER, THE PAYMENTS, ONE TRAILER.
       01  PAY-RECORD.
           05  PAY-TYPE            PIC X.
               88  PAY-HEADER      VALUE 'H'.
               88  PAY-DETAIL      VALUE 'D'.
               88  PAY-TRAILER     VALUE 'T'.
           05  PAY-ACCOUNT         PIC 9(6).
           05  PAY-DATE            PIC 9(8).
           05  PAY-AMOUNT          PIC S9(7)V99 COMP-3.
           05  PAY-REFERENCE       PIC X(12).
           05  FILLER              PIC X(8).
       01  PAY-TRAILER-RECORD REDEFINES PAY-RECORD.
           05  TRL-TYPE            PIC X.
           05  TRL-COUNT           PIC 9(6).
           05  TRL-TOTAL           PIC S9(9)V99 COMP-3.
           05  FILLER              PIC X(27).
