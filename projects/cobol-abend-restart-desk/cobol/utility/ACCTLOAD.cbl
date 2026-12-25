       IDENTIFICATION DIVISION.
       PROGRAM-ID. ACCTLOAD.
      * BUILDS THE INDEXED ACCOUNT FILE FROM A SEQUENTIAL COPY.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT ACCTSEQ  ASSIGN TO "ACCTSEQ"
               ORGANIZATION SEQUENTIAL.
           SELECT ACCTFILE ASSIGN TO "ACCTFILE"
               ORGANIZATION INDEXED ACCESS RANDOM
               RECORD KEY ACCT-NUMBER FILE STATUS WS-STATUS.
       DATA DIVISION.
       FILE SECTION.
       FD  ACCTSEQ.
       01  SEQ-RECORD              PIC X(40).
       FD  ACCTFILE.
           COPY ACCTREC.
       WORKING-STORAGE SECTION.
       01  WS-STATUS               PIC XX.
       01  WS-END                  PIC X VALUE 'N'.
       PROCEDURE DIVISION.
       0000-MAIN.
           OPEN INPUT ACCTSEQ OUTPUT ACCTFILE
           PERFORM UNTIL WS-END = 'Y'
               READ ACCTSEQ
                   AT END
                       MOVE 'Y' TO WS-END
                   NOT AT END
                       WRITE ACCT-RECORD FROM SEQ-RECORD
                       IF WS-STATUS NOT = '00'
                           DISPLAY 'ACCTLOAD FILE STATUS ' WS-STATUS
                           MOVE 16 TO RETURN-CODE
                           MOVE 'Y' TO WS-END
                       END-IF
               END-READ
           END-PERFORM
           CLOSE ACCTSEQ ACCTFILE
           STOP RUN.
