# Cross-team abuse desk: one attacker, three teams

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cross-team-abuse-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![PHP](https://img.shields.io/badge/PHP-777BB4)
![Symfony](https://img.shields.io/badge/Symfony-000000)
![React 18](https://img.shields.io/badge/React-18-61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6)

An online chess service has a security team, a safety team and an anti-cheat team. One
attacker can touch all three, while each team sees its own part. This desk puts the parts side
by side, shows who a response would stop and who it would hurt, and tests a fix before closing.

**Live demo: [cross-team-abuse-desk-demo.tanglement.dev](https://cross-team-abuse-desk-demo.tanglement.dev)**

The accounts, teams' findings and events are invented.

![Three attacks with their risk levels, and what each team can see about the first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-team-abuse-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Stolen logins feeding a cheat ring**. The **Under this choice** column shows that teams acting alone miss two attackers.
2. Choose **Restrict every account on a linked device or card**. All six attackers are caught. Fill **Reason for this response** and press **Apply response**. The risk drops to Medium.
3. Press **Ship fix and close**. It is refused, because the starting limit blocks only half the recorded attack. Drag the slider to 4 and press it again. The risk drops to Low.
4. Open **One payment card behind a run of free trials** and choose **Block every network the flagged accounts used**. It stops the five attackers and also restricts five genuine members: four on the school network and one on mobile.
5. Press **Board report** to read the risk register, with the same text under **Text for the quarterly pack**.

## What it does

| Tab | What it does |
|---|---|
| Attacks | Three invented attacks: what each team holds, three responses to compare, and a limit to test |
| Board report | A risk level, a short statement, an owner and a next step for each attack |
| Decision log | The stored responses and fixes, with time and reason |

## Why it is built this way

- **Accounts are linked by device and card, not by network.** The linked response starts at flagged accounts and follows shared devices and cards until no new account appears. It misses a group in which no account is flagged.
- **Each response shows both sides.** Attackers stopped sit next to genuine members restricted. This works because the sample data marks who is genuine, which a real system would not know.
- **A fix closes only when a replay passes.** It must block at least 80% of the recorded attack events and no genuine ones. The events carry no times, so "per hour" in a label is not simulated.
- **The risk level comes from fixed rules.** Low means the chosen response stops all the attackers and the weakness is closed, Medium means one of the two, High means neither. Genuine members restricted by mistake do not raise the level.

![A fix refused because the replay blocks only half of the attack](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-team-abuse-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON| P[PHP built-in server]
  P --> A[Symfony API]
  A --> D[Linking, replay and risk classes]
  A --> S[Invented sample data]
  A --> Q[(Decision database)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, built with Vite |
| API | PHP with Symfony |
| Data | Decisions in one database file through PDO (`pdo_sqlite`), sample data written in code |
| Tests | PHPUnit, PHPStan, Vitest |

## Run it

Needs Docker. The page is then at http://localhost:8080.

```bash
cd projects/cross-team-abuse-desk
docker build -t cross-team-abuse-desk .
docker run -p 8080:8080 cross-team-abuse-desk
```

## Technical details

- **Privacy:** there is no sign-in. Visitors share one database, so your reason text is visible to others, and **Reset sample data** clears it for everyone.
- **Reasons:** the server refuses a response whose reason is empty or only ordinary spaces. A fix records its own reason from the replay.
- **Storage:** the newest 200 decisions are kept. State is read from them, so a very old choice can drop away.
- **Replay order:** where an attacker and a genuine member share a key, the genuine events are counted first.
- **Versions:** PHP 8.3 or later.
- **Tests:** six PHPUnit tests drive the API in PHP, with PHPStan at level 6, two Vitest tests and a type check for the page.
- **Not included:** roles, a real event stream, trained detection models and mobile apps.
