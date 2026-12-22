# territory-quota-cosell-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://territory-quota-cosell-desk-demo.tanglement.dev

![territory screen with quarterly target, accounts and a customer brief](docs/screenshot.png)

For someone who sells automation software to mid-sized companies in Taiwan and has to hit a number every quarter. It shows which deals to work now, how far they get towards the target, what to say to each executive in English or Mandarin, and which delivery partner can take the job. All companies, partners and figures are invented.

## Try it
1. Press **Reset sample data**. The top row shows the **Quarterly target** and **Still uncovered** NT$3.82M.
2. Click **Alishan Precision** and press **Log recovery plan**. Its expansion changes from *Blocked* to *Work now* and the forecast rises to NT$9.24M.
3. Click **Banyan Mutual Insurance** and press **繁體中文**. The executive brief and the competitor note appear in Traditional Chinese.
4. In **Delivery partner**, choose **Lotusfield Automation**. It is refused because that partner has not delivered in insurance.
5. Press **Deal slips to next quarter**. The plan is rebuilt and **Still uncovered** becomes NT$3.91M.

## Why it is built this way
- The plan is chosen by checking every combination of open deals against the meetings left and each partner's free teams, so the best deal by size is not picked if it does not fit the quarter.
- A deal that needs more weeks than the quarter has left is shown as blocked, not counted as hope.
- An existing customer with a late go-live cannot be asked to buy more until a recovery plan is logged.
- Brief figures are calculated from the account's volume, handling time and hourly cost, so both languages always carry the same numbers.

## Technical details
- Python 3.11 and FastAPI (API docs at `/docs`), one page of plain HTML and JavaScript, one Docker image.
- Planning rules are in `src/territorydesk/rules.py`; sample data is in `data.py`. State is held in memory and is shared by all visitors.
- Stage odds, weeks, meetings per stage and the 70% automation share are fixed assumptions. Briefs are templates; no language model is called.
- Tests (pytest) cover the planning limits, replanning, partner refusal and that both briefs carry the calculated figures.
- Not included: sign-in, a CRM connection, saved data.

```sh
docker build -t territory-desk . && docker run -p 8080:8080 territory-desk
```
