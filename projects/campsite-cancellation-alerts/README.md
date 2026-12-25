# Campsite Cancellation Alerts

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://campsite-cancellation-alerts-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React Native 0.86](https://img.shields.io/badge/React_Native-0.86-20232a?logo=react&logoColor=61DAFB)](https://reactnative.dev/)
[![Expo 57](https://img.shields.io/badge/Expo-57-000020?logo=expo&logoColor=white)](https://expo.dev/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)

Campers lose a trip when the campground they want is sold out. This app lets them ask to be
told when cancellations open their whole stay. One Alerts screen is built for both a website and a
phone app, on one set of rules.

**Live demo: [campsite-cancellation-alerts-demo.tanglement.dev](https://campsite-cancellation-alerts-demo.tanglement.dev)**

All campgrounds, campers and bookings are invented.

![Website search results beside the phone preview after a message was sent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campsite-cancellation-alerts/docs/main.webp)

## Try it

1. Press **Alert me** beside "Cedar Hollow" on the website side. The row reads **Alert set**, and the phone preview lists it under **My alerts** as **Waiting for a cancellation**.
2. Switch on **Offline** on the phone and press **Alert me** beside "Granite Bench" there. The phone reads **Saved on this phone, waiting to sync** and the website does not change.
3. Switch **Offline** off. The website then shows **Alert set** for "Granite Bench". The phone's own list can lag until its next update.
4. Press **A camper cancels one night**. The log says one of two nights is open and no message was sent.
5. Press it again. The phone shows "Cedar Hollow opened for your dates", and the website row reads "Site A1 held for you".

## Screens

| Screen | What it does |
|---|---|
| Search and alerts | Website search by check-in and check-out date, beside the phone preview |
| Campground page | A page per campground with the July nights that start fully booked |
| Field report | A sample ticket where an alert shows the night before, with faulty and fixed date code by time zone |
| Build plan | How the feature splits across web, phone and server, and release steps still to do |

## Why it is built this way

- **One screen component serves the phone app and the web preview.** `shared/AlertsScreen.tsx` is written with React Native parts. The Expo app imports it, and the website draws it with React Native for Web. Limit: the preview runs in a browser, so it does not show how a real phone behaves.
- **A match needs one site free for the whole stay.** `match` in `shared/domain.ts` checks each night on each site, after a cancellation. A request for dates already open makes no alert. Limit: a stay split across two sites is not offered.
- **An offer marks its nights as booked.** Alerts are checked in the order they reach the server, so a later one does not match those same nights in the same pass. Limit: once a campground's sites have all been offered, the demo's cancel button can free a held night. Each visitor has a separate copy, so there is no queue between people.
- **A request sent twice makes one alert.** Each request carries an id, and the server also skips a second alert for the same campground and dates. Limit: requests still queued on the phone are lost if the app or page reloads.
- **A night is a calendar date, not a moment.** `formatNight` reads and shows it in UTC, so the phone's time zone does not move it. Limit: times of day, such as check-in hours, would need the campground's zone.

![Faulty and fixed date code compared for a chosen phone time zone](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campsite-cancellation-alerts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Expo app] --> S[AlertsScreen]
  P[Phone preview on the website] --> S
  W[Next.js pages] --> API[Route handlers]
  S --> API
  API --> D[Shared rules]
  API --> M[(Visitor state in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Phone app | React Native 0.86, Expo 57 |
| Website | Next.js 16, React 19, React Native for Web for the preview |
| Shared | TypeScript rules, API client and screen |
| Server | Next.js route handlers |
| Tests | Vitest for the rules and the API |

## Run it

Needs Node 22. The first three commands run the website on port 3000. For the phone app, open a second terminal and put your computer's network address in place of the one shown.

```bash
npm ci
npm test
npm run dev
```

```bash
cd mobile
npm ci
EXPO_PUBLIC_API_URL=http://192.168.1.20:3000 npx expo start
```

## Technical details

- **Identity:** the website keeps a random id in a cookie. The phone app makes a new id at each start, so it does not share alerts with the website. There is no sign-in.
- **Without `EXPO_PUBLIC_API_URL`** the phone app talks to the live demo.
- **Limits:** state is in memory for at most 500 visitors, and is lost on a restart or after 6 idle hours. The website's cookie also expires 6 hours after it is set. A stay is 1 to 7 nights and a visitor holds at most 12 alerts.
- **Data:** five campgrounds with fixed bookings in July 2027.
- **Tests:** night counting, date display in two time zones, whole-stay matching, order of alerts, repeated requests, open dates and visitor separation.
- **Bundles:** the CI script builds the app's JavaScript for iOS and Android. It does not build signed app files, and the plan page says the app has not been submitted to either store.
- **Not included:** push notifications, maps, payments and real campground data.
