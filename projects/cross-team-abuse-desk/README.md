# cross-team-abuse-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cross-team-abuse-desk-demo.tanglement.dev

![three attacks ranked by risk, with what each team can see about the first](docs/screenshot.png)

An online chess service has a security team, a safety team and an anti-cheat team. One attacker touches all three, and each team sees only its part. This desk puts the parts side by side, shows who each response would catch and who it would hurt, checks that a fix ends the whole kind of attack, and writes the risk up for leadership. All data is invented.

## Try it

1. Press **Reset sample data**, then **Stolen logins feeding a cheat ring**. The **Under this choice** column shows that teams acting alone miss two attackers.
2. Select **Restrict every account on a linked device or card**. All six attackers are caught. Fill **Reason for this response** and press **Apply response**. The risk drops to Medium.
3. Under **Close the whole weakness**, press **Ship fix and close**. It is refused: a limit of 10 blocks only half the attack. Drag the slider to 4 and press it again. The risk drops to Low.
4. Press **One payment card behind a run of free trials** and select **Block every network the flagged accounts used**. It stops every attacker and also restricts five genuine members at a school.
5. Press **Board report** to read the register and copy the text under **Text for the quarterly pack**.

## Why it is built this way

- Accounts are linked through shared devices and payment cards, followed link by link. Networks are not followed, because strangers share them.
- Every response shows genuine members restricted next to attackers stopped, so the trade-off is chosen, not discovered later. The invented data knows who is genuine, which a real system would learn from appeals and review.
- A weakness can only be closed when a replay of the recorded events blocks at least 80% of the attack and no genuine use. Restricting accounts is not the same as fixing the cause.
- The risk level and its wording come from fixed rules on the recorded decisions, so the report cannot say more than the desk knows.

## Technical details

- PHP 8.3 and Symfony 7 API, SQLite with parameterised SQL. Rules for linking, replay and risk are plain classes in `src/Domain`.
- React 18 and TypeScript, built with Vite.
- Tests: PHPUnit drives the HTTP API (linking results, false positives, reasons required, replay refusals, risk levels), PHPStan level 6, Vitest and a type check for the web code. All run in CI.
- Not included: sign-in and roles, a real event stream, trained detection models, mobile apps. Visitors share one database.

```sh
docker build -t cross-team-abuse-desk . && docker run -p 8080:8080 cross-team-abuse-desk
```
