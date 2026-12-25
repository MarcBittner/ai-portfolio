# What backs the sentences in the README

- "7 of 12 standard answers are untrue" | tests/test_desk.py:26 | pytest; counted by hand: keys, patching, access, hosting, outbound, SOC 2 and backup are false for Customer cloud
- "Five drafts get an approved answer that fits. Three have none and go to the teams that own them." | tests/test_desk.py:41 | pytest; pressed Fix all 8 in the container
- "Put first is refused, because Dunmore Rail would then be late." | tests/test_desk.py:55 | pytest; by hand: 3 days of backup and then 2 of the diagram end on Fri 5 Mar, needed Tue 2 Mar
- "Escalate brings it to Wed 3 Mar." | tests/test_desk.py:55 | pressed in the container; by hand: 3 working days from Mon 1 Mar
- "The reply takes back a sales promise from 12 Feb and gives a date for the three open answers." | tests/test_desk.py:99 | pytest; read in the reply
- "3 of the 9 answers you sent Harrow Valley Health are no longer true" | tests/test_desk.py:120 | pytest; by hand: patching, hosting and outbound differ between Customer cloud and On-premises
- "Two answers are replaced. One is withdrawn, because no approved answer exists yet, and Infrastructure gets the request." | tests/test_desk.py:141 | pytest; pressed Send corrections in the container
- "Six customers by review date, each with its most urgent state" | src/answerdesk/data.py:189 | counted on the page
- "Checks four deployments against the rules the customer set, and names the rule that breaks" | tests/test_desk.py:109 | pytest
- "Code compares each answer with the facts of the deployment." | tests/test_rules.py:9 | pytest
- "A missing answer goes to its owner, not to a model." | tests/test_desk.py:41 | pytest; the model is called from the cover note alone
- "A sent answer that became untrue is withdrawn without waiting for a new one." | tests/test_desk.py:141 | pytest
- "A language model may write the cover note only." | src/answerdesk/api.py:150 | searched for other callers; ran a gateway that answers well, overclaims, fails with 500 and hangs
- "each tab gets its own copy, and the server keeps the latest 300." | tests/test_api.py:64 | pytest; two tabs side by side in a browser
- "A finish day comes from playing the team queues ahead with the code that runs a real day." | tests/test_desk.py:202 | pytest compares each date shown with the day the answer came
