# Booking waitlist release

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://booking-waitlist-release-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A company that sells class bookings has two problems. A full class turns customers away, and some
classes are sold past their size. This demo is one release that fixes both, shown before and after:
a waitlist, a new booking screen, an expired promo code field removed, and the overselling fixed.

**Live demo: [booking-waitlist-release-demo.tanglement.dev](https://booking-waitlist-release-demo.tanglement.dev)**

All people and classes are invented.

![The class cards after the release, with seats left and a waitlist](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booking-waitlist-release/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Before the release**. Under **Book a class** choose **Sunrise breathwork**, fill in **Name** and **Email**, set **Seats** to 3 and press **Submit booking**. The front desk list reads "10 booked of 8".
2. With the form still filled in, type `SPRING` in **Promo code** and press **Submit booking**. The page says **That promo code has expired.** and books nothing.
3. Press **After the release**. Each class is now a card with its seats left, and the promo code field is gone.
4. On **Cold plunge intro** press **Join waitlist**, fill in **Name** and **Email** and press **Confirm**. The card lists you as first on the waitlist.
5. On the same card press **Cancel** next to the first booking. The note says that you moved up from the waitlist.

## What it does

| Part of the page | What it does |
|---|---|
| Before the release | The old form and the front desk list, with the old faults kept so you can see them |
| After the release | A card per class with a seat bar, the bookings, the waitlist and a booking form |
| Waitlist with automatic move-up | Holds a party that does not fit, and books it when enough seats are freed |
| Reset sample data | Restores the sample classes and bookings for both versions |

## Why it is built this way

- **Seats are counted, not bookings.** A booking holds one to four people. The old version counted a party of three as one, which is how the class was oversold. The old version on the page still does this on purpose.
- **Two people do not get the same last seat.** The seat check and the new booking share one transaction that takes the write lock first. This relies on SQLite, which lets one writer in at a time; another database would need its own lock.
- **A freed seat goes to the first party that fits.** A party that is too big keeps its place, and the next one is tried. The cost is that a large party can wait a long time while smaller ones pass it.
- **Existing bookings survive the change.** One migration adds the booking status and drops the promo code column. Old bookings become booked. The codes stored in that column are lost.

![The old version showing a class with ten seats booked of eight](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/booking-waitlist-release/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page: before or after] --> V[Django: views.py]
  V --> S[services.py: booking rules]
  S -->|before| O[Count bookings]
  S -->|after| N[Count seats, else waitlist]
  N --> P[On cancel: move up who fits]
  O --> D[(Database file)]
  N --> D
  P --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, Django 5, gunicorn |
| Page | React 18, built with Vite and served by whitenoise |
| Data | One database file through `django.db.backends.sqlite3`, with immediate transactions |
| Tests | pytest with pytest-django, and Vitest |

## Run it

Needs Python 3.11 or newer and Node 20 or newer. Start in this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm test && npm run build && cd ..
pytest -q
python -m booking.prepare
gunicorn booking.wsgi:application --bind 0.0.0.0:8080
```

Then open http://localhost:8080. `python -m booking.prepare` creates the tables and loads the sample data. `DB_PATH` sets where the database file goes.

## Technical details

- **Privacy:** the lists show names but leave out email addresses. Type invented details: visitors share the data and there is no sign-in.
- **Limits:** a class takes 30 entries at most, cancelled ones included, until the sample data is reset. In the new version an email address can hold one place per class.
- **Cancelling:** anyone who opens the page can cancel a booking.
- **Two versions in one app:** each class is stored once per version, and a release value picks the rules. This is for the demo; the old path would be deleted after a real rollout.
- **Data:** four sample classes. `src/booking/prepare.py` resets them each time it runs.
- **Tests:** they cover both versions, the waitlist order, 16 bookings sent by eight workers in parallel, the migration and the API. Vitest covers the seat summary text.
- **Not included:** sign-in, payments, and messages to people who move up from the waitlist.
