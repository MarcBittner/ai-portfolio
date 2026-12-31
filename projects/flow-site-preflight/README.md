# Flow and site pre-release check

![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)
![HTML](https://img.shields.io/badge/HTML-E34F26)
![PowerShell](https://img.shields.io/badge/PnP_PowerShell-012456)

A small team builds an approval flow and a SharePoint site for another department. Before release
somebody has to see that the flow will not trigger itself, that the data policy will let it run,
and that the wrong people cannot open the files.

**Live demo: [flow-site-preflight.demo.tanglement.ai](https://flow-site-preflight.demo.tanglement.ai)**

All sample data is made up. Nothing connects to Microsoft 365; a pasted export stays in the browser.

## Try it

1. Press **Take the tour**, or press **Check flow** at once.
2. Press the **Fix** button on each finding until the verdict reads Ready to release.
3. Open **Site access** and press **Check access**.

## What it does

- Flow definition (JSON): connectors against a business / non-business / blocked policy, an
  update trigger that writes back to its own list, typed-in keys, site addresses and mailboxes,
  Get items without pagination, and no run-after-failure step. Each finding can be applied to the
  definition.
- Permission table (CSV `item,type,list,principal,principaltype,role`): grants to Everyone, to
  guests who can edit, to single people, and Full Control outside the Owners group. It writes the
  PnP PowerShell that removes them and the script that puts them back.

The rules are plain JavaScript in `src/flowcheck/static/rules.js`; FastAPI only serves the files.
The checks cover the rules listed here and nothing else. Review a script before running it.

## Run

    pip install -e .[dev] && uvicorn flowcheck.api:app
    npm test && pytest
