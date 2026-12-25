      * LOAN ACCOUNT, 40 BYTES. KEY IS THE ACCOUNT NUMBER.
       01  ACCT-RECORD.
           05  ACCT-NUMBER         PIC 9(6).
           05  ACCT-NAME           PIC X(20).
           05  ACCT-BALANCE        PIC S9(7)V99 COMP-3.
           05  ACCT-LAST-PAID      PIC 9(8).
           05  FILLER              PIC X.
