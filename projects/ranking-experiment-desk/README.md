# Ranking experiment desk

Live: https://ranking-experiment-desk.demo.tanglement.ai

Which games should a player see next, and is the new list really better? Mix four signals (popular, played together, player taste, trending), check the mix on a week it has not seen, look at one player's five and why, then read an A/B test before shipping.

- **Offline:** weeks 1 to 7 learn, week 8 is held out; NDCG@5 and hit rate against the popularity list, a bootstrap interval on the per-player difference, results by player group and the players it does worse for.
- **Policy in code:** a player with a play limit gets no promotional list.
- **A/B readout:** split (sample ratio) check first, then sample size, interval and p value. A simulated logging fault shows why the split check comes first. It also reads counts from your own test.

All players, games and numbers are made up; visitors in the simulated test click according to hidden tastes. No money is taken and nothing is deployed to a real product.

```
pip install -e ".[dev]" && pytest -q
uvicorn rankdesk.api:app --port 8080
```
