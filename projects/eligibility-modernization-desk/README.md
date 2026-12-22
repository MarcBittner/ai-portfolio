# eligibility-modernization-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://eligibility-modernization-desk-demo.tanglement.dev

![cutover screen with three open differences](docs/screenshot.png)

A team is moving veteran health care eligibility decisions out of an old system into a new service. If the two disagree, a veteran could land in the wrong priority group. This desk runs every application through both, explains each difference, and blocks the switch until all of them are settled. The applications are invented and the rules are simplified.

## Try it

1. Press **Reset sample data**. **Open differences** shows 3.
2. Press **Route decisions to new service**. It is refused because differences are still open.
3. Press **Correct the new service** on both cards that have it. On the third card fill in **Why the legacy result is wrong** and press **Keep new behaviour**.
4. Press **Route decisions to new service**. **Live decisions** changes to *New service*.
5. Press **Take records system down**, then **Submit application**. The event shows *Retrying*, then *Parked for replay*. Press **Bring records system back**, then **Replay parked events**. It shows *Delivered*.

## Why it is built this way

- The old rules are called over SOAP and left unchanged, so they stay a true baseline while the new service is corrected.
- The API itself refuses the cutover while a difference is open, and only allows the resolution that the written policy supports. Keeping a new result needs a written reason.
- The enrollment and its event are saved in one transaction. A downstream outage delays delivery but cannot lose an enrollment.
- Rollback is one button, because routing is data and not a new release.

## Technical details

- Java 21, Spring Boot 3, Spring Data JPA with Hibernate, Maven, OpenAPI with Swagger UI at `/swagger-ui/index.html`.
- React 19 and TypeScript, built with Vite. Keyboard reachable, labelled controls, live status messages, works on a phone.
- A SOAP endpoint at `/legacy/eligibility` stands in for the old system.
- H2 database in memory. Data resets on restart and visitors share it.
- Tests: JUnit for the rules, the SOAP round trip, the cutover gate and event retries, run by `mvn verify` in the image build. Vitest for the screen wording.
- Not included: sign-in, a message broker, a permanent database, a full accessibility audit.

```sh
docker build -t eligibility-modernization-desk . && docker run -p 127.0.0.1:8080:8080 eligibility-modernization-desk
```
