# emr-wave-readiness-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://emr-wave-readiness-desk-demo.tanglement.dev

![go-live waves with what blocks each clinic](docs/screenshot.png)

A group of vein clinics is moving to a new electronic medical record (EMR), a few clinics at a time. If a clinic switches too early, a booked procedure can happen with no valid insurer approval and the claim is denied. This screen shows which clinics are ready for their date, what stops the others, and lets the platform owner clear each item. All clinics, patients and numbers are invented.

## Try it

1. Press **Reset sample data**. Six clinics are listed, one is **Ready**, and **Procedures at risk** reads 7.
2. Press **Birch Hollow**, then **Go live**. It is refused: one procedure has no usable authorization.
3. Press **Copy to new EMR** next to S. Frye, then **Go live**. The clinic turns **Live** and the old EMR wind-down list appears.
4. Press **Dover Mills**, then **Run again** beside the failed test. It still fails because of free-text notes. Press **Use standard**, then **Run again**, and it passes.
5. Press **Alder Creek**. Type a sentence in **Reason for exception** and press **Approve exception**. It shows as an approved exception in the decision log.

## Why it is built this way

- Readiness is computed from the records, never typed in, so a clinic cannot be marked ready while something is wrong.
- The server refuses a go-live with open blockers. The screen is not the control.
- An authorization counts only if it is in the new EMR, matches the procedure code and is still valid on the procedure date. Copying a record fixes the first fault and nothing else.
- Clinics may differ from the standard only with a written reason. Ultrasound findings get no exception, because insurers read them on approval requests.

## Technical details

- Python 3.11 and FastAPI, a JSON API (`/docs`) and one HTML page with plain JavaScript.
- State is held in memory: it resets on restart and visitors share it.
- Tests use pytest and cover each authorization fault, the refused go-live, the exception rules and clearing every clinic.
- Not included: sign-in, a real EMR or clearinghouse connection, a database. The 14-day go-live window is a chosen setting.

```sh
docker build -t emr-wave-readiness-desk . && docker run -p 8080:8080 emr-wave-readiness-desk
```
