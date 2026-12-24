       IDENTIFICATION DIVISION.
       PROGRAM-ID. PAYPOST.
      *----------------------------------------------------------------
      * POSTS LOAN PAYMENTS TO THE ACCOUNT FILE, IN PLACE.
      * A CHECKPOINT IS WRITTEN AFTER EVERY N PAYMENT RECORDS.
      * RETURN CODE 0 IN BALANCE, 4 IN BALANCE WITH ITEMS TO REVIEW,
      * 8 OUT OF BALANCE, 16 A FILE COULD NOT BE USED.
      *----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT PARMCARD ASSIGN TO "PARMCARD"
               ORGANIZATION LINE SEQUENTIAL.
           SELECT PAYFILE  ASSIGN TO "PAYFILE"
               ORGANIZATION SEQUENTIAL FILE STATUS WS-PAY-STATUS.
           SELECT ACCTFILE ASSIGN TO "ACCTFILE"
               ORGANIZATION INDEXED ACCESS RANDOM
               RECORD KEY ACCT-NUMBER FILE STATUS WS-ACCT-STATUS.
           SELECT JOURNAL  ASSIGN TO "JOURNAL"
               ORGANIZATION SEQUENTIAL.
           SELECT CHECKPT  ASSIGN TO "CHECKPT"
               ORGANIZATION SEQUENTIAL FILE STATUS WS-CKP-STATUS.
           SELECT REJECTS  ASSIGN TO "REJECTS"
               ORGANIZATION SEQUENTIAL.
           SELECT SUSPENSE ASSIGN TO "SUSPENSE"
               ORGANIZATION SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  PARMCARD.
       01  PARM-RECORD.
           05  FILLER              PIC X(8).
           05  PARM-RESTART        PIC X.
           05  FILLER              PIC X(7).
           05  PARM-EVERY          PIC 9(4).
       FD  PAYFILE.
           COPY PAYREC.
       FD  ACCTFILE.
           COPY ACCTREC.
       FD  JOURNAL.
           COPY JRNREC.
       FD  CHECKPT.
           COPY CKPREC.
       FD  REJECTS.
       01  REJECT-RECORD           PIC X(40).
       FD  SUSPENSE.
       01  SUSPENSE-RECORD         PIC X(40).
       WORKING-STORAGE SECTION.
       01  WS-SWITCHES.
           05  WS-PAY-STATUS       PIC XX.
           05  WS-ACCT-STATUS      PIC XX.
           05  WS-CKP-STATUS       PIC XX.
           05  WS-END              PIC X VALUE 'N'.
               88  END-OF-PAYMENTS VALUE 'Y'.
           05  WS-TRAILER          PIC X VALUE 'N'.
               88  TRAILER-SEEN    VALUE 'Y'.
       01  WS-COUNTERS.
           05  WS-RECORD-NO        PIC 9(6) VALUE 0.
           05  WS-SKIP-TO          PIC 9(6) VALUE 0.
           05  WS-SINCE-CHECKPOINT PIC 9(6) VALUE 0.
           05  WS-POSTED           PIC 9(6) VALUE 0.
           05  WS-REJECTED         PIC 9(6) VALUE 0.
           05  WS-SUSPENSE         PIC 9(6) VALUE 0.
           05  WS-HANDLED          PIC 9(6) VALUE 0.
       01  WS-MONEY.
           05  WS-POSTED-TOTAL     PIC S9(9)V99 COMP-3 VALUE 0.
           05  WS-REJECTED-TOTAL   PIC S9(9)V99 COMP-3 VALUE 0.
           05  WS-NEW-BALANCE      PIC S9(7)V99 COMP-3 VALUE 0.
           05  WS-DIFFERENCE       PIC S9(9)V99 COMP-3 VALUE 0.
       01  WS-SHOW                 PIC -(9)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           PERFORM 1000-OPEN-FILES
           PERFORM 2000-NEXT-RECORD UNTIL END-OF-PAYMENTS
           PERFORM 9000-REPORT
           CLOSE PAYFILE ACCTFILE JOURNAL CHECKPT REJECTS SUSPENSE
           STOP RUN.

       1000-OPEN-FILES.
           OPEN INPUT PARMCARD
           READ PARMCARD
               AT END MOVE SPACES TO PARM-RECORD
           END-READ
           CLOSE PARMCARD
           IF PARM-EVERY NOT NUMERIC OR PARM-EVERY = 0
               MOVE 5 TO PARM-EVERY
           END-IF
           OPEN INPUT PAYFILE
           OPEN I-O ACCTFILE
           IF WS-PAY-STATUS NOT = '00' OR WS-ACCT-STATUS NOT = '00'
               DISPLAY 'PAYPOST  FILE STATUS PAYFILE ' WS-PAY-STATUS
                   ' ACCTFILE ' WS-ACCT-STATUS
               MOVE 16 TO RETURN-CODE
               STOP RUN
           END-IF
           IF PARM-RESTART = 'Y'
               PERFORM 1100-READ-CHECKPOINT
               OPEN EXTEND JOURNAL CHECKPT REJECTS SUSPENSE
               DISPLAY 'PAYPOST  RESTART AFTER RECORD ' WS-SKIP-TO
           ELSE
               OPEN OUTPUT JOURNAL CHECKPT REJECTS SUSPENSE
               DISPLAY 'PAYPOST  START FROM THE FIRST RECORD'
           END-IF.

       1100-READ-CHECKPOINT.
           OPEN INPUT CHECKPT
           IF WS-CKP-STATUS = '00'
               PERFORM UNTIL WS-CKP-STATUS NOT = '00'
                   READ CHECKPT
                       NOT AT END
                           MOVE CKP-RECORD-NO TO WS-SKIP-TO
                           MOVE CKP-POSTED TO WS-POSTED
                           MOVE CKP-POSTED-TOTAL TO WS-POSTED-TOTAL
                           MOVE CKP-REJECTED TO WS-REJECTED
                           MOVE CKP-REJECTED-TOTAL
                               TO WS-REJECTED-TOTAL
                           MOVE CKP-SUSPENSE TO WS-SUSPENSE
                   END-READ
               END-PERFORM
               CLOSE CHECKPT
           END-IF.

       2000-NEXT-RECORD.
           READ PAYFILE
               AT END
                   SET END-OF-PAYMENTS TO TRUE
               NOT AT END
                   EVALUATE TRUE
                       WHEN PAY-HEADER
                           CONTINUE
                       WHEN PAY-TRAILER
                           SET TRAILER-SEEN TO TRUE
                           SET END-OF-PAYMENTS TO TRUE
                       WHEN OTHER
                           ADD 1 TO WS-RECORD-NO
                           IF WS-RECORD-NO > WS-SKIP-TO
                               PERFORM 3000-PAYMENT
                           END-IF
                   END-EVALUATE
           END-READ.

       3000-PAYMENT.
           IF PAY-AMOUNT NUMERIC
               PERFORM 3100-POST
           ELSE
               PERFORM 3400-SUSPEND
           END-IF
           ADD 1 TO WS-SINCE-CHECKPOINT
           IF WS-SINCE-CHECKPOINT >= PARM-EVERY
               PERFORM 3900-CHECKPOINT
           END-IF.

       3100-POST.
           MOVE PAY-ACCOUNT TO ACCT-NUMBER
           READ ACCTFILE
               INVALID KEY
                   PERFORM 3200-REJECT
               NOT INVALID KEY
                   SUBTRACT PAY-AMOUNT FROM ACCT-BALANCE
                       GIVING WS-NEW-BALANCE
                   PERFORM 3300-UPDATE
           END-READ.

       3200-REJECT.
           ADD PAY-AMOUNT TO WS-REJECTED-TOTAL
           ADD 1 TO WS-REJECTED
           WRITE REJECT-RECORD FROM PAY-RECORD.

       3300-UPDATE.
           MOVE WS-RECORD-NO TO JRN-RECORD-NO
           MOVE ACCT-RECORD TO JRN-BEFORE
           WRITE JRN-RECORD
           MOVE WS-NEW-BALANCE TO ACCT-BALANCE
           MOVE PAY-DATE TO ACCT-LAST-PAID
           REWRITE ACCT-RECORD
           ADD 1 TO WS-POSTED
           ADD PAY-AMOUNT TO WS-POSTED-TOTAL.

       3400-SUSPEND.
           ADD 1 TO WS-SUSPENSE
           WRITE SUSPENSE-RECORD FROM PAY-RECORD
           DISPLAY 'PAYPOST  AMOUNT NOT NUMERIC, RECORD '
               WS-RECORD-NO ' ACCOUNT ' PAY-ACCOUNT ' TO SUSPENSE'.

       3900-CHECKPOINT.
           MOVE WS-RECORD-NO TO CKP-RECORD-NO
           MOVE WS-POSTED TO CKP-POSTED
           MOVE WS-POSTED-TOTAL TO CKP-POSTED-TOTAL
           MOVE WS-REJECTED TO CKP-REJECTED
           MOVE WS-REJECTED-TOTAL TO CKP-REJECTED-TOTAL
           MOVE WS-SUSPENSE TO CKP-SUSPENSE
           WRITE CKP-RECORD
           MOVE 0 TO WS-SINCE-CHECKPOINT
           DISPLAY 'PAYPOST  CHECKPOINT AFTER RECORD ' WS-RECORD-NO.

       9000-REPORT.
           ADD WS-POSTED WS-REJECTED WS-SUSPENSE GIVING WS-HANDLED
           DISPLAY 'PAYPOST  POSTED    ' WS-POSTED
           MOVE WS-POSTED-TOTAL TO WS-SHOW
           DISPLAY 'PAYPOST  POSTED TOTAL   ' WS-SHOW
           DISPLAY 'PAYPOST  REJECTED  ' WS-REJECTED
           DISPLAY 'PAYPOST  SUSPENSE  ' WS-SUSPENSE
           IF NOT TRAILER-SEEN
               DISPLAY 'PAYPOST  NO TRAILER, OUT OF BALANCE'
               MOVE 8 TO RETURN-CODE
           ELSE
               SUBTRACT WS-POSTED-TOTAL WS-REJECTED-TOTAL
                   FROM TRL-TOTAL GIVING WS-DIFFERENCE
               MOVE TRL-TOTAL TO WS-SHOW
               DISPLAY 'PAYPOST  TRAILER TOTAL  ' WS-SHOW
               PERFORM 9100-BALANCE
           END-IF.

       9100-BALANCE.
           EVALUATE TRUE
               WHEN TRL-COUNT NOT = WS-HANDLED
                   DISPLAY 'PAYPOST  COUNT DIFFERS, OUT OF BALANCE'
                   MOVE 8 TO RETURN-CODE
               WHEN WS-SUSPENSE > 0
                   MOVE WS-DIFFERENCE TO WS-SHOW
                   DISPLAY 'PAYPOST  SUSPENSE BY DIFFERENCE ' WS-SHOW
                   MOVE 4 TO RETURN-CODE
               WHEN WS-DIFFERENCE NOT = 0
                   DISPLAY 'PAYPOST  TOTAL DIFFERS, OUT OF BALANCE'
                   MOVE 8 TO RETURN-CODE
               WHEN WS-REJECTED > 0
                   DISPLAY 'PAYPOST  IN BALANCE, REJECTS TO REVIEW'
                   MOVE 4 TO RETURN-CODE
               WHEN OTHER
                   DISPLAY 'PAYPOST  IN BALANCE'
                   MOVE 0 TO RETURN-CODE
           END-EVALUATE.
