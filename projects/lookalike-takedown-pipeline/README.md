# lookalike-takedown-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://lookalike-takedown-pipeline-demo.tanglement.dev

![sources, their cost, and the cases found](docs/screenshot.png)

Criminals copy a company's name to make fake sites, social accounts and apps that steal passwords and money. This demo collects new items from four sources, scores which ones are impersonating a credit union, and drafts the request to take them down. It also shows what each source costs and what happens when one stops answering. The company and all the data are invented.

## Try it

1. Press **Reset sample data**. Four sources show as **healthy**, with the money each has spent and its cost per threat.
2. Press **Break** on the *Certificate logs* row, then **Run collection cycle** twice. Its status reads **paused: one probe a cycle**, **Waiting** grows to 8, and **Checkpoint** does not move. The other sources carry on.
3. Press **Restore** on the same row, then **Run collection cycle** twice. **Waiting** returns to 0 and the pipeline log says *Certificate logs is back*.
4. Under **Cases**, press **harb0rcu-login.com**, read why it scored 100, then press **Approve takedown**. A draft report appears. Nothing is sent.
5. Type `0.30` into **Budget per cycle $**, press **Set budget**, then **Run collection cycle**. The two expensive sources read **skipped: over budget** and their records wait for later.

## Why it is built this way

- A source's checkpoint moves only after its records are stored, so an outage delays work and loses none.
- A failing source gets one cheap probe per cycle after two bad cycles, because retrying a dead source costs money.
- When money is short, sources that have found the most threats per cent spent are read first, and each gets one page before any gets two.
- Scoring is plain rules and every point has a stated reason, so an analyst can check a case before asking someone else to remove a site. A person approves every takedown.

## Technical details

- Go 1.22, standard library only. A JSON API and a small HTML and JavaScript page compiled into one binary.
- Sources are read concurrently. One domain spelled two ways becomes one case. Records that cannot be parsed are kept aside with the reason.
- Look-alike detection covers swapped characters such as `0` for `o`, Cyrillic letters that look Latin, and one-letter typos.
- Tests cover merging duplicates, official sites never becoming cases, an outage followed by recovery matching a run with no outage, the budget cap, closed cases staying closed, and the API. CI runs them with the race detector.
- Not included: real data sources, sending reports, storage (data is in memory, shared by all visitors and reset on restart), sign-in, and any language model.

```sh
docker build -t lookalike-takedown-pipeline . && docker run -p 8080:8080 lookalike-takedown-pipeline
```
