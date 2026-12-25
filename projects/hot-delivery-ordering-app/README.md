# Hot delivery ordering app

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hot-delivery-ordering-app-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React Native](https://img.shields.io/badge/React_Native-20232A?logo=react&logoColor=61DAFB)](https://reactnative.dev/)
[![Expo](https://img.shields.io/badge/Expo-000020?logo=expo&logoColor=white)](https://expo.dev/)

A restaurant dinner sent to someone's home is only good for so long, even in a sealed vessel.
This ordering app checks each dish against the trip to the customer's area before it can be
bought, then follows the order and the reusable vessels back.

**Live demo: [hot-delivery-ordering-app-demo.tanglement.dev](https://hot-delivery-ordering-app-demo.tanglement.dev)**

The restaurants, dishes and times are invented.

![Menu showing which dishes hold for the trip to one area, with a basket](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hot-delivery-ordering-app/docs/main.webp)

## Try it

1. On **Order**, press **North Hills**. Seared scallops now read "Too far: 20 min short" and cannot be added.
2. Press **Midtown**, then **Add** on Seared scallops and Lobster bisque. The **Basket** shows the trip time against the most delicate dish, and a refundable deposit.
3. Switch on **Simulate weak signal** and press **Place order**. The first reply is thrown away, the app sends again, and the screen says there is 1 order, not 2.
4. Press **Move to next step** four times, choose **Tomorrow 9 to 11 am**, then press **Move to next step** once more. The deposit is refunded.
5. Open **Dispatch** to see orders not yet delivered, least spare minutes first. Open **Design kit** and press **Wireframe** to restyle the app.

## What it does

| Part | What it does |
|---|---|
| Order | Delivery area, restaurant, dishes marked holds, tight or too far, and the basket |
| Track | The order's stage, serving minutes left and vessel pickup times |
| Dispatch | Orders on the server, with a button that moves an order on when it can, and a reset |
| Design kit | Colors and type, and a switch between wireframe and visual design |

## Why it is built this way

- **One set of hold-time rules for app and server.** The same TypeScript module marks dishes on screen and checks a posted order. Limit: times are fixed estimates for three areas, with no live traffic.
- **A retry does not make a second order.** Each order carries a key the app chose before sending, and the server returns the earlier order for a key it has seen. Limit: the server remembers the latest 60 keys in memory, so a restart or a reset forgets them.
- **Vessels are closed out after a pickup time is chosen.** The server refuses that last step until the order has one. Limit: nothing records that a vessel really came back.
- **One code base for web and phones.** Screens are written once in React Native, and the layout puts the basket beside the menu on a wide window. Limit: the web version is what has been used on screen; the phone bundles have not been run on a device.
- **Looks come from tokens.** Shared parts read colors and type sizes from a theme, so wireframe and visual design share one set of screens. Limit: there are two themes, fixed in code.

![Order tracking after a lost reply, showing one order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hot-delivery-ordering-app/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Expo app: web, iOS, Android] -->|JSON| S[Node server]
  S --> O[(Orders in memory)]
  R[Shared hold-time rules] --- A
  R --- S
  S --> W[Built web files]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Expo, React Native, react-native-web |
| State | React hooks |
| Server | Node's built-in HTTP server |
| Data | Orders in memory, menu in code |
| Tests | Node's test runner |
| Packaging | Docker, one container |

## Run it

Needs npm and Node; the tests and build were run on Node 24, and the container uses Node 22.

```bash
npm ci
npm test
npm run build
npm start            # http://localhost:8080
```

## Technical details

- **Trip time:** 8 minutes of loading, the drive for the area, and 5 minutes at the door. A dish with 0 to 9 minutes spare is marked tight.
- **Basket:** one restaurant at a time, up to 9 of each dish, with a $6 refundable deposit for each vessel.
- **Server:** `/api/orders` to list and place, then `/api/orders/:id/advance` and `/api/orders/:id/pickup`, plus `/api/reset` and `/health`. Placing an order needs an `Idempotency-Key` header.
- **Shared data:** every visitor sees and can change the same orders. The server keeps the latest 60 and a restart brings back the samples.
- **Stages:** placed, cooking, sealed, on the road, delivered, vessels returned. In the demo you move them yourself.
- **Tests:** they cover the hold-time rules, the basket total, the lost-reply retry, server refusals and the vessel return order. The project script for CI also type checks, builds the web app and bundles for iOS and Android.
- **Not included:** sign-in, payment, live driver location and app store builds.
