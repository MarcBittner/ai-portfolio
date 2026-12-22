# endpoint-update-ring-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://endpoint-update-ring-board-demo.tanglement.dev

![release calendar with a blocked macOS update](docs/screenshot.png)

A company has thousands of laptops and phones, and each update has to reach nearly all of them by a set day without breaking anyone's work. This board shows which update will miss its target, stops a bad one from spreading, and says who a security rule would lock out. The fleet and all its data are invented.

## Try it

1. Press **Reset sample data**. **macOS** reads **Blocked**; the other three releases read **On track**.
2. Press **Promote to next ring**. It is refused: 12.3% of updated Macs have a fault and the VPN client crashes.
3. Press **Push the compatible VPN client**, then **Advance one day**, then **Promote to next ring**. The broad ring opens, and macOS now reads **Will miss target** (93% against 95%).
4. Press **File exception** for the 140 held build Macs. The forecast rises to 97% and macOS reads **On track**.
5. Open **Security controls**, set **Mode** to **Enforce** and press **Preview rule**. Enforcement is refused because it would lock out 161 devices, shown by region.

## Why it is built this way

- The forecast runs the same daily simulation and the same gates as the live board, so it cannot promise what the gates would not allow.
- Rollback differs by platform. Windows and Linux can go back to the old build. Macs and phones cannot, so there the ring only stops.
- The ring policy is a file checked by one set of rules in the tests and on the page. A release without a tested rollback fails.
- A language model may reword the leadership update. Code rejects a draft that adds a number or a cause, drops a platform or loses an exception, and the page shows the built-in text instead.

## Technical details

- Python 3.11 and FastAPI. The page is plain HTML and JavaScript with no build step.
- 6,350 devices held in memory. State resets on restart or with the reset button, and visitors share it.
- Tests: pytest covers the gates, the forecast, exceptions, rollback, the access preview, the policy checks and the model guard.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the built-in text is used.
- Not included: real device management connections, sign-in, storage.

```sh
docker build -t endpoint-update-ring-board . && docker run -p 8080:8080 endpoint-update-ring-board
```
