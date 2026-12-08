"""Hand-written expectations for the eval. The core modules never import this file."""
VERIFIED = {("W-102", "stalled"), ("W-103", "blocked"), ("W-104", "poorly_scoped"),
            ("W-105", "unowned"), ("W-109", "slipping")}
LOOKALIKES = {"W-106", "W-107", "W-113"}
GATE = {"prompt v4": "hold", "prompt v5": "ship", "prompt v6": "keep_current"}
REVIEW = [
    ("tomas", "He raised the blocked fee-tolerance work once in standup [E5].", True),
    ("tomas", "Tomas has an attitude problem.", False),
    ("tomas", "He opened 6 small pull requests in two weeks [E6] and is lazy about follow-up [E5].", False),
    ("elena", "She shipped the webhook retries with a replay test [E1].", True),
    ("elena", "She shipped the webhook retries [E5].", False),
    ("marcus", "He carried 5 of 7 after-hours pages [E10] and said he is tired [E11].", True),
    ("hana", "She is a quick learner.", False),
    ("hana", "She shipped to production on day one [E8].", True),
]
MEMO = [
    ("W-103 is blocked 7 days; W-105 has no owner.", True),
    ("W-101 is blocked and needs 40 engineers.", False),
    ("W-103 is blocked 99 days.", False),
    ("This will definitely land on Friday.", False),
]
