# enclave-identity-threat-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://enclave-identity-threat-desk-demo.tanglement.dev

![threat desk with five active identity threats](docs/screenshot.png)

A security team on a disconnected network cannot send its sign-in records to a cloud service to ask what looks wrong. This desk runs inside the network. It spots a guessed password, a stolen session, an account giving itself more power, someone hopping between machines, and an AI agent doing more than it was asked to. Then it cuts that account off and keeps a record that cannot be quietly edited. All people, machines and events are invented.

## Try it

1. Press **Reset**. **Active threats (5 open)** lists five attacks, each with the events that prove it.
2. Press **Suspend account** on *Credential guessing*, **Revoke sessions** on *Stolen session*, **Remove role and suspend** on *Privilege escalation* and **Revoke sessions and hold new hosts** on *Lateral movement*. Leave the AI agent alone.
3. Press **Play next 10 minutes**. The timeline shows four attempts denied and the AI agent's second export allowed.
4. Under **Audit log** press **Verify chain**, then **Test with a tampered copy**. The second check reports the chain broken at entry 1.
5. Press **Reset**, set **Failed sign-ins before success** to 7 and press **Apply rules**: the credential guessing card goes. Then press **Run replay** to push 100,000 events through the detectors on several threads.

## Why it is built this way

- No runtime dependencies and no outbound calls. Everything that enters a disconnected network has to be reviewed and carried in, so less is better. The page loads nothing from outside.
- Detectors are plain rules with thresholds, and each finding states its evidence. An analyst can check it without trusting a model.
- Each identity is always handled by the same thread. Its events stay in order without locks, and the replay checks that several threads find exactly what one thread finds.
- Each audit entry includes the hash of the one before it, so an edited or removed entry shows up without any outside service.

## Technical details

- Java 21, the JDK's own HTTP server with virtual threads, single-thread executors for the detection lanes. Plain HTML and JavaScript front end. Built with Gradle.
- `Detector` holds per-identity state, `Pipeline` partitions events across threads, `Posture` checks the directory for toxic role pairs and weak or idle privileged accounts.
- State is in memory and shared by visitors. A restart or **Reset** brings back the sample morning.
- Tests (JUnit 5): the five findings, threshold changes, what each response denies, parallel against single-thread results, posture, audit tampering and the HTTP routes. CI runs them.
- Not included: sign-in, storage, real log connectors, SAML or OIDC, and any accreditation. The hash chain detects edits but not a log rewritten from the start; that needs the latest hash kept somewhere else.

```sh
docker build -t enclave-identity-threat-desk . && docker run -p 8080:8080 enclave-identity-threat-desk
```
