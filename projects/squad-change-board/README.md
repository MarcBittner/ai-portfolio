# squad-change-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://squad-change-board-demo.tanglement.dev

![board with features, velocity and cards in review](docs/screenshot.png)

A small product team adds features, redesigns them, removes them and fixes bugs, often all in the same week. This board stops a change that would break something else: a feature cannot be removed while another depends on it, and a bug fix needs a named test. The product and its work are invented.

## Try it

1. Press **Reset demo**. On the card **Retire SMS reminders (email only)**, press **Move to Doing**. It is refused because the reminder digest email still needs SMS reminders.
2. On the card **Double booking when two people click the last slot**, type a name in **test name**, press **Name test**, then **Move to Review**.
3. On the same card, press **Move to Shipped**. Today's velocity bar grows and the open bug leaves the feature list.
4. Press **End the day**. A new day starts and the forecast is recalculated from finished days.

## Why it is built this way

- The server enforces the rules, so they hold however a change is made.
- The forecast uses finished days only, so a half finished day does not skew it.
- Removals and bug fixes are ordinary cards with their own rules, so they are planned like new work.

## Technical details

- Python 3.11 and FastAPI for the API, React and Vite for the page, one Docker image.
- Tests (pytest) cover blocked and allowed removals, the test rule for bugs, column order, velocity, the forecast and the API.
- Not included: sign-in, several teams, durable storage. The board is shared by all visitors and resets on restart.

```sh
docker build -t squad-change-board . && docker run -p 8080:8080 squad-change-board
```
