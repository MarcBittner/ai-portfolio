# repeat-page-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://repeat-page-desk-demo.tanglement.dev

![table of repeating IT pages with a fix button on each](docs/screenshot.png)

A small IT team gets paged for the same things again and again: a full disk, a Mac that stopped reporting, a door controller that dropped off the network. This desk lists a month of those pages, shows the fix for each one, and replays the month to show which pages a person would still get. It also lists security settings in company tools that someone changed by hand, and builds the change that puts them back. All data is invented.

## Try it

1. Read the top row of the table: **Ubuntu server disk over 90% full** fired 11 times and a person got 11 pages.
2. In that row press **Turn fix on**. The row changes to 2 pages and 8 fixed by itself. Below, under **Every time it fired**, the `reports-db` server still pages, because its database grew and the fix will not delete data.
3. Press **Turn on every fix**. The counters read 7 pages a person gets, 29 fixed by itself, 2 repeats folded in.
4. Open **Settings changed by hand**. Tick the box in the Okta row and press **Build the change**. It is stopped: the emergency (break-glass) account would be locked out.
5. Tick **Keep the break-glass account out of the new Okta rule** and press **Build the change** again. The Terraform rule appears, with that account excluded.

## Why it is built this way

- Every fix has one condition under which it may run. A fix that runs in the wrong case hides a real fault, such as a dead internet link or a failing switch.
- When the condition is not met, a person is paged once and repeats on the same host within four hours join that page.
- Fixes are shown as the file an engineer would review (Puppet, FortiOS, shell, Python), so nothing changes without being read first.
- The settings change is stopped before it can lock out the emergency account, because that mistake cannot be undone from inside Okta.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API). Plain HTML and JavaScript front end with no build step.
- The server keeps no state. The page sends which fixes are on and the API replays the events in `src/repeatpage/data.py`.
- Fix files are in `src/repeatpage/fixes/`.
- Tests (pytest) cover the replay counts, that no fix runs outside its condition, repeat folding, the lock-out stop, the API, and that the Python and shell fix files parse.
- Not included: connections to real monitoring, Jamf, Okta or network devices, sign-in, and running any fix. The Puppet, FortiOS and Terraform text is not checked by those tools here.

```sh
docker build -t repeat-page-desk . && docker run -p 8080:8080 repeat-page-desk
```
