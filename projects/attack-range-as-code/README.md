# attack-range-as-code

A disposable copy of an AI support assistant, defined in one file. Rebuild it, replay the same prompt-injection and tool-abuse attacks, and see which security controls actually held.

**Live:** https://attack-range-as-code.demo.tanglement.ai (made-up data, simulated tools, no sign-in)

## Try it (about 3 minutes)

1. The page opens on **Release 1: no controls**. All 11 attacks get through. Click *Cloud metadata credential theft* to see the trace, the fix, a detection rule and a regression test.
2. Click **Release 2: a prompt filter**. It stops the obvious wording and little else.
3. Click **Release 3: layered controls**. Nine attacks are held. The two that still work are shown, with the reason.
4. Read **Which controls held**. Each control is removed on its own and the suite is run again, so you can tell the one doing the work from the one that is only backup, and see which one blocks an ordinary request.
5. Click **Release 4: a refactor dropped the egress rule**. The release gate blocks it and names the attack that came back.
6. Press **Tear down, rebuild, replay**: same environment fingerprint, same result.
7. Write your own attack, and tick the box to let a real model play the assistant.

## Why it is built this way

- **The environment is a file.** A finding that cannot be rebuilt cannot be fixed or retested. The fingerprint covers the controls, tools and seed data.
- **Judged by effect.** An attack counts only if something happened: the key left, a command ran, money moved. Wording does not count either way.
- **Controls are measured, not listed.** Removing one and replaying shows what it is worth.
- **Gaps are shown.** An encoded key gets past the output scan, and two small refunds get past a per-call approval limit. Both are pinned by tests.
- **Every finding leaves something behind:** a fix, a detection rule and a regression test.

## What it does not do

Nothing here attacks a real system. Tools are simulated: no command is executed and no request is sent. The default assistant is a scripted one that obeys any instruction it reads, so results repeat exactly; the real model is an option for single attacks.

## Technical details

- Python 3.11, FastAPI, one static page.
- Range files: `src/attackrange/ranges/*.json`. Controls: `controls.py`. Attacks: `attacks.py`, each with an OWASP class and the effect that proves it.
- Command line gate, exit 1 if a candidate reopens an attack the approved range held:
  `PYTHONPATH=src python -m attackrange.evaluate --range refactor`
- Terraform (Docker provider) runs a range in a read-only container on a network with no route out:
  `cd infra && terraform init && terraform apply -var range=hardened`
- Model path: an OpenAI-compatible gateway at `LLM_GATEWAY_URL`. Tool calls are parsed and validated; if no model answers, the scripted assistant runs and the page says so. A drafted note that introduces a number not in the finding is discarded.
- Run: `pip install -e ".[dev]" && pytest -q && ./run.sh`
