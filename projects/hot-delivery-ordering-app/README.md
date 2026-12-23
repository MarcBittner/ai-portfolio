# hot-delivery-ordering-app

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://hot-delivery-ordering-app-demo.tanglement.dev

![ordering screen with two dishes in the basket](docs/screenshot.png)

A restaurant dinner sent to someone's home is only good for so long, even in a sealed, insulated vessel. This ordering app checks every dish against the trip to the customer's area before they can buy it, then follows the order and gets the reusable vessels back. The restaurants, dishes and times are invented.

## Try it

1. On **Order**, press **North Hills**. Seared scallops now read **Too far: 20 min short** and their **Add** button is off.
2. Press **Midtown**, then **Add** on Seared scallops and Lobster bisque. The **Basket** shows the trip time against the most delicate dish, and a refundable deposit per vessel.
3. Turn on **Simulate weak signal** and press **Place order**. The first reply is thrown away, the app sends again, and the **Track** screen says there is 1 order, not 2.
4. Press **Move to next step** four times, choose **Tomorrow 9 to 11 am**, then press **Move to next step** once more. The deposit is refunded.
5. Open **Dispatch** to see orders sorted by spare minutes. Open **Design kit** and press **Wireframe**: every screen changes from the visual design to a wireframe.

## Why it is built this way

- One Expo (React Native) code base covers iOS, Android and the web, so a screen is designed and built once. The layout moves to two columns on a wide screen.
- The hold-time rules are one TypeScript module used by both the app and the server. The screen cannot offer what the server would refuse.
- Each order carries a key the app chose before sending. A retry after a lost reply finds the first order instead of making a second charge.
- Colors, type, spacing and corners are tokens read by every component. That is why a wireframe look and a visual design can share one set of screens.

## Technical details

- Expo, React Native, react-native-web, TypeScript. State is React hooks.
- A small Node 22 server serves the web build and a JSON API. Orders are kept in memory, reset on restart, and are shared by all visitors.
- Tests (`npm test`) cover the hold-time rules, the basket total, the lost-reply retry, server refusals and the vessel return order. CI also type checks, builds the web app and bundles for iOS and Android.
- Not included: sign-in, payment, live driver location, app store builds. The browser version is what has been exercised on screen; the iOS and Android bundles are built but were not run on a device.

```sh
docker build -t hot-delivery-ordering-app . && docker run -p 8080:8080 hot-delivery-ordering-app
```
