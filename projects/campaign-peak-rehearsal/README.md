# Campaign peak rehearsal

Before a big marketing send: will the store take the orders, which part gives first, and what is the least work that fixes it?

Live: https://campaign-peak-rehearsal.demo.tanglement.ai

- Model of the order path (storefront, cart, checkout, payments, stock, order management, ERP, warehouse), minute by minute.
- Queues keep orders but build a backlog; the drain time is shown.
- Searches every set of fixes that fits the weeks available for the cheapest one that holds.
- All figures are made up. Replace the capacities with your own load-test results.

Stack: Python 3.11, FastAPI, plain HTML, CSS and JavaScript, Docker.

```
./run.sh setup && ./run.sh test && ./run.sh serve
```
