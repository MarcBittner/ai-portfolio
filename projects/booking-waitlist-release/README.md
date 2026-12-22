# booking-waitlist-release

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://booking-waitlist-release-demo.tanglement.dev

![booking screen after the release](docs/screenshot.png)

A company that sells class bookings has two problems: a full class turns customers away, and some classes are sold past their size. This demo is one release that fixes both, shown before and after. It adds a waitlist, redesigns the booking screen, removes a promo code field that had expired, and fixes the overselling bug. All people and classes are invented.

## Try it

1. Press **Reset sample data**, then **Before the release**. In **Book a class** choose **Sunrise breathwork**, type a **Name** and **Email**, set **Seats** to 3 and press **Submit booking**. The front desk list reads **10 booked of 8**.
2. Type `SPRING` in **Promo code** and press **Submit booking** again. The screen says **That promo code has expired.** and nothing is booked.
3. Press **After the release**. Each class is now a card with its seats left, and there is no promo code field.
4. On **Cold plunge intro** press **Join waitlist**, fill in **Name** and **Email** and press **Confirm**. The card shows you as **waitlist #1**.
5. On the same card press **Cancel** next to **Ines**. The note says you moved up from the waitlist.

## Why it is built this way

- Seats are counted, not bookings. One booking can hold up to four people, and counting bookings is what oversold the class.
- The seat check and the insert run in one transaction that takes the write lock first, so two people cannot both get the last seat. A test sends 16 bookings at once.
- A party too big for the freed seats keeps its place and the next one that fits moves in, so a seat is not left empty.
- The old behaviour stays in the code behind a release flag so both versions can be tried side by side. In a real product that path would be deleted after rollout.

## Technical details

- Python 3.11 and Django 5 on SQLite, served by gunicorn. React 18 front end built with Vite. One Docker image.
- The booking rules are in `src/booking/services.py`. A second migration adds the booking status and drops the promo code column, keeping existing bookings.
- Tests: pytest covers the before and after behaviour, the waitlist order, simultaneous bookings, the migration and the API. Vitest covers the seat summary shown on each card. Both run in CI.
- Sample data is loaded at start, visitors share it, and **Reset sample data** restores it.
- Not included: sign-in, payments, emails to people who move up.

```sh
docker build -t booking-waitlist-release . && docker run -p 8080:8080 booking-waitlist-release
```
