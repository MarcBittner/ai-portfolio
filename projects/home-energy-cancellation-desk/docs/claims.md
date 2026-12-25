# Claims

- "Each team's rate is a named SQL query." | src/cancdesk/metrics.sql:1 | read the four named queries; pressed Show SQL on the Finance card: the query text appeared
- "A call reason comes from the model's own weights." | src/cancdesk/model.py:49 | read reasons(): coefficient times scaled value, top two above 0.15; live list showed one or two reasons per row
- "Scores come from projects the model did not train on." | src/cancdesk/model.py:28 | read split(): sorted by signing date, cut at three quarters, so the two sets share no row; holdout() picks recent rows once loaded
- "The server checks a retrained model before it goes live." | src/cancdesk/service.py:84 | pytest: promote before retrain gives 409; live: gain 0.137 passed and v2 went live
- "A partner row that breaks a rule is held back." | src/cancdesk/contracts.py:44 | live: Load partner file gave 34 accepted, 6 held with rule and owner
- "Finance says 22.7%, Consumer 20.7%, Operations 3.1% and the agreed definition 22.3%." | src/cancdesk/metrics.py:28 | read on the live demo after Reset sample data
- "It accepts 34 rows and holds back 6, each with the broken rule and the team that fixes it." | src/cancdesk/data.py:70 | live Load partner file

## Not run
- Docker image: not built (no image builds on this machine).

## Pictures
pending (added by the program)

## Unsure
none
