# Campsite cancellation alerts

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://campsite-cancellation-alerts-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React Native 0.86](https://img.shields.io/badge/React_Native-0.86-20232a?logo=react&logoColor=61DAFB)](https://reactnative.dev/)
[![Expo 57](https://img.shields.io/badge/Expo-57-000020?logo=expo&logoColor=white)](https://expo.dev/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)

Campers lose a trip when the campground they want is sold out. This app lets them ask to be
told when a cancellation opens their whole stay. The same feature works on a website and in a
phone app, built from one set of rules.

**Live demo: [campsite-cancellation-alerts-demo.tanglement.dev](https://campsite-cancellation-alerts-demo.tanglement.dev)**

All campgrounds, campers and bookings are invented.

![Website search results beside the phone app after a message was sent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campsite-cancellation-alerts/docs/search-and-phone.webp)

## Try it

1. Press **Alert me** beside **Cedar Hollow** under the website. The row reads **Alert set**, and the phone lists it under **My alerts** as **Waiting for a cancellation**.
2. Switch on **Offline** on the phone and press **Alert me** beside **Granite Bench**. The phone reads **Saved on this phone, waiting to sync** and the website does not change.
3. Switch **Offline** off. The phone reads **Synced 1 saved request(s)** and the website shows **Alert set** for Granite Bench.
4. Press **A camper cancels one night**. The list below says one of two nights is open and no message was sent.
5. Press it again. The phone shows **Cedar Hollow opened for your dates**, and the website row reads **Site A1 held for you**.

The first visit can take a minute while the demo wakes.

## Screens

| Screen | What it does |
|---|---|
| Search and alerts | Website search by check-in and check-out date, beside the phone screen |
| Campground page | One page per campground, with its fully booked July nights |
| Field report | A sample support ticket: an alert shows the night before. Compares faulty and fixed date code by time zone |
| Build plan | How the feature splits across web, phone and server, and the release steps still to do |

## Why it is built this way

- **One screen component serves the phone app and the web preview.** `shared/AlertsScreen.tsx` is written with React Native parts. The Expo app imports it, and the website draws it with React Native for Web. The preview is a browser, so it does not show native behaviour such as push messages.
- **A message goes out when one site is free for the whole stay.** `match` in `shared/domain.ts` checks each night on each site. It does not offer a stay split across two sites.
- **The first camper to ask is served first, and the offered site is held.** Alerts are matched in the order they were set, and the offered nights are booked at once. The demo has no timer that releases a hold.
- **A request sent twice makes one alert.** The phone gives each request an id before it is queued, and the server skips an id it has. Requests queued on the phone are lost if the page is reloaded.
- **A night is a calendar date, not a moment.** `formatNight` reads and shows it in UTC, so the phone's time zone does not move it. Times of day, such as check-in hours, would need the campground's zone.

![Faulty and fixed date code compared for a Los Angeles phone](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campsite-cancellation-alerts/docs/field-report.webp)

## Architecture

```mermaid
flowchart LR
  A[Expo app<br/>iOS and Android] --> S[AlertsScreen<br/>React Native]
  P[Phone preview<br/>on the website] --> S
  W[Next.js pages] --> API[Route handlers]
  S --> API
  API --> D[Shared rules<br/>domain.ts]
  API --> M[(Visitor state<br/>in memory)]
  S --> D
  W --> D
```

## Stack

| Layer | Choice |
|---|---|
| Phone app | React Native 0.86, Expo 57 |
| Website | Next.js 16 (App Router), React 19, React Native for Web for the preview |
| Shared | TypeScript rules, API client and screen |
| Server | Next.js route handlers, state held in memory |
| Tests | Vitest for the rules and the API, and an iOS and Android bundle build |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run dev          # website on http://localhost:3000
cd mobile && npm ci
EXPO_PUBLIC_API_URL=http://YOUR-LAN-ADDRESS:3000 npx expo start
```

## Technical details

- **Privacy:** each browser gets a random id in a cookie, and the app sends its own id in a header. The id is not a sign-in. No names or contact details are asked for.
- **Limits:** state is in memory, for at most 500 visitors, and is dropped after 6 idle hours or a restart. A stay is 1 to 7 nights and a visitor holds at most 12 alerts.
- **Data:** five campgrounds with fixed bookings in July 2027.
- **Tests:** they cover night counting, date display in two time zones, whole-stay matching, order in line, repeated requests, open dates and visitor separation.
- **Bundles:** CI builds the app's JavaScript for iOS and Android. It does not build signed app files, and the app has not been run on a physical device or submitted to a store.
- **Not included:** push notifications, maps, payments and real campground data.
