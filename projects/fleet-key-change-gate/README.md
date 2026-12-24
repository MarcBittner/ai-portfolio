# fleet-key-change-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://fleet-key-change-gate-demo.tanglement.dev

![main screen](docs/screenshot.png)

A security product has sensors standing in customers' networks. They log in to the cloud with a key and send evidence. A small change to the cloud setup can replace that key without anybody noticing, and then the sensors are locked out and nobody can reach them. This demo reads the planned change before it runs, names each sensor it would cut off, and shows the safe order. Below it runs a small fleet on which you can try both ways. The sensors, customers and records are invented.

## Try it

1. Read the verdict for **rename-ingest-users.plan.json**. It names 41 of 60 sensors at 5 customers. Press **harbor-07** on the right to see why a new user name replaces a key, with the line of the plan that says so.
2. Press **Show me on the live fleet**, then **Apply the plan as written**. The sensors get 401 and an alert fires after about ten seconds. The list **What the cluster says** stays green.
3. Press **Send enrolment codes**, and **Stop the gateway for 20 seconds** while it recovers. After about a minute the **Evidence ledger** shows which records came late, and which minutes of the sensor `mesa-04` are lost.
4. Press **Reset the fleet**, wait until the page says **Healthy**, and press **Add the new keys**. After about 30 seconds press **Remove old keys**. It is refused because of `quill-03` and `tern-05`. Press **Give it the key by hand** and **Wake it**, wait about 12 seconds, and press **Remove old keys** again. It is accepted, and the ledger shows no gap.
5. Under **Take it with you**, open the change record. It shows for each old key when it was last used. **Check your own plan** checks your file in the browser tab and does not upload it.

**3-minute tour** leads through the same steps. One visitor at a time can change the fleet, and the others watch. After four minutes without a click it goes back to healthy by itself.

## Why it is built this way

- **Two applies, with proof in between.** `create_before_destroy` only changes the order inside one apply. The plan still destroys the old key in that apply, before a sensor has checked in. So the tool refuses it too. The second apply passes only when every sensor that held the key has sent with the new one, and the old one was unused for longer than the longest check-in. A silent sensor blocks the removal, because silence is not proof.
- **Two sources for who uses a key.** Inside the cluster, the references in the plan show it. Outside, the fleet list shows it, with the last use of each key. If neither knows a user, the tool says so and asks a person to confirm. It never calls that safe.
- **The ledger counts records, not time.** Each record has a running number. A gap closes only when the records arrive, or when the sensor reports that its full disk threw them away. A wrong clock or a record sent twice does not change the result.
- **One set of rules.** The command line, the page and the live fleet run the same Go code. In the page it is WebAssembly, because a plan file holds secrets and should not leave the tab.

## Technical details

**Stack.** Go, `terraform-json`, SQLite without a C compiler, Prometheus, React with TypeScript.

**How it is put together.** One container runs four processes: the gateway, the fleet of 60 sensors, Prometheus, and the control process with the page. Sensors sign each batch with their key (HMAC over body, time and number). The gateway allows two active keys per sensor and a limited number of batches at once. Above that it answers 429. Sensors wait a random and growing time after a failure, and send the oldest records first. The alerts on the page are the ones Prometheus evaluated.

**The command.**

```
go build -o keygate ./cmd/keygate
./keygate -now 2026-03-02T12:00:00Z plans/rename-ingest-users.plan.json plans/fleet.csv
```

It exits with 0 for pass, 2 for refused, 3 for "a person has to confirm" and 1 for a file it cannot read. The sample list is from an earlier day, so the example passes that time with `-now`. Leave it out for your own fresh list. `plans/fleet.csv` shows the columns.

**The sample plans** were made with Terraform and the public AWS provider, offline and with invented credentials. `infra/make-plans.py` makes them again.

**Tests** cover the verdict for each sample plan and login type, the removal rule with a fixed clock, the ledger against random loss, repeats and disorder, the signature check, each alert rule, and the Kubernetes files against the published Go types. An end-to-end test starts the real processes and runs the outage, the recovery and the safe order. Another test compares the WebAssembly result with the command line for all sample plans.

**On real AWS** a deleted access key is gone for good as well, and a user may have two, so the order is the same. The last use that AWS reports comes with a delay, so the wait has to be longer. The better end state is no long-lived key at all: short-lived credentials or certificates, with a separate identity that is used only for enrolment.

**Not included.** No AWS account and no cluster are used. The sensors are small programs, not appliances, and most of them check in every 6 to 12 seconds to keep a run short. There is no Grafana, because of its memory. The change record is not an assessment. A restart gives a new fleet with new keys and an empty ledger.

**Run it.**

```
docker build -t fleet-key-change-gate . && docker run --rm -m 512m -p 8080:8080 fleet-key-change-gate
```
