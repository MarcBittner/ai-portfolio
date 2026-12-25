       IDENTIFICATION DIVISION.
       PROGRAM-ID. BACKOUT.
      *----------------------------------------------------------------
      * PUTS BACK THE BEFORE IMAGES WRITTEN AFTER THE LAST CHECKPOINT,
      * NEWEST FIRST, SO AN ACCOUNT PAID TWICE ENDS AT ITS OLDEST IMAGE.
      *----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT CHECKPT  ASSIGN TO "CHECKPT"
               ORGANIZATION SEQUENTIAL FILE STATUS WS-CKP-STATUS.
           SELECT JOURNAL  ASSIGN TO "JOURNAL"
               ORGANIZATION SEQUENTIAL FILE STATUS WS-JRN-STATUS.
           SELECT ACCTFILE ASSIGN TO "ACCTFILE"
               ORGANIZATION INDEXED ACCESS RANDOM
               RECORD KEY ACCT-NUMBER FILE STATUS WS-ACCT-STATUS.
       DATA DIVISION.
       FILE SECTION.
       FD  CHECKPT.
           COPY CKPREC.
       FD  JOURNAL.
           COPY JRNREC.
       FD  ACCTFILE.
           COPY ACCTREC.
       WORKING-STORAGE SECTION.
       01  WS-CKP-STATUS           PIC XX.
       01  WS-JRN-STATUS           PIC XX.
       01  WS-ACCT-STATUS          PIC XX.
       01  WS-LAST                 PIC 9(6) VALUE 0.
       01  WS-IMAGES               PIC 9(6) VALUE 0.
       01  WS-I                    PIC 9(6) VALUE 0.
       01  WS-TABLE.
           05  WS-IMAGE            PIC X(40) OCCURS 1000.
       PROCEDURE DIVISION.
       0000-MAIN.
           OPEN INPUT CHECKPT
           PERFORM UNTIL WS-CKP-STATUS NOT = '00'
               READ CHECKPT
                   NOT AT END MOVE CKP-RECORD-NO TO WS-LAST
               END-READ
           END-PERFORM
           CLOSE CHECKPT
           OPEN INPUT JOURNAL
           PERFORM UNTIL WS-JRN-STATUS NOT = '00'
               READ JOURNAL
                   NOT AT END
                       IF JRN-RECORD-NO > WS-LAST
                           ADD 1 TO WS-IMAGES
                           MOVE JRN-BEFORE TO WS-IMAGE (WS-IMAGES)
                       END-IF
               END-READ
           END-PERFORM
           CLOSE JOURNAL
           OPEN I-O ACCTFILE
           PERFORM VARYING WS-I FROM WS-IMAGES BY -1 UNTIL WS-I = 0
               MOVE WS-IMAGE (WS-I) TO ACCT-RECORD
               REWRITE ACCT-RECORD
               IF WS-ACCT-STATUS NOT = '00'
                   DISPLAY 'BACKOUT  FILE STATUS ' WS-ACCT-STATUS
                   MOVE 16 TO RETURN-CODE
               END-IF
           END-PERFORM
           CLOSE ACCTFILE
           DISPLAY 'BACKOUT  ' WS-IMAGES
               ' UPDATES TAKEN BACK AFTER RECORD ' WS-LAST
           STOP RUN.
