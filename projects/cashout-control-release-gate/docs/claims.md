# Claims and how each was checked

- "The first change stops $30,925, but only $9,715 of that is fraud loss avoided." | src/releasegate/evidence.py:119 | Recounted from the downloaded sample CSV with separate code: 30,925 stopped, 18,290 too new to judge, 2,921 real users, 9,715 fraud.
- "Press **Release** to pay the wrongly held cash-outs, then **Open the fix**." | src/releasegate/week.py:100 | Walked the path in a browser at two widths. 20 released, of which 19 are real users in the sample.
- "Each idea from a model goes through the same four checks as a change made by hand." | src/releasegate/suggest.py:58 | Sent one good and one bad idea from a stand-in gateway. The bad one was listed with its reason.
- "An answer must fit a fixed list of signals and two actions, or it is dropped." | src/releasegate/suggest.py:140 | Sent an unknown signal, the action "pay", prose, empty content and a wrong shape. The rule search took over each time.
- "After 15 seconds without an answer the rule search takes over, and the page says which of the two you are reading." | src/releasegate/suggest.py:164 | Ran against a gateway that hangs for 40 seconds. The answer came after 15.1 seconds.
- "If most of the spike breaks the record of a signal the rule does not hunt with, the rule comes out." | src/releasegate/week.py:102 | Put 88 accounts on one phone. The rule stayed and nothing was released.
