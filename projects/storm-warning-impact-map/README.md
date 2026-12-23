# storm-warning-impact-map

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://storm-warning-impact-map-demo.tanglement.dev

![storm warning map with a flood warning, a drawn area and the sites inside it](docs/screenshot.png)

A weather forecaster has minutes to decide where a flood or thunderstorm warning goes. This map takes river and storm readings as they arrive, says which hazard has no warning yet, and shows who is inside an area before the warning is issued: how many people, and which schools and hospitals. The region, readings and people are all invented.

## Try it

1. Press **Reset sample data**. The clock reads 14:00 and the banner says no hazard is unwarned.
2. Press **Receive next readings** twice. At 14:30 the banner asks for a flash flood warning and a severe thunderstorm warning, and **Messages the feed rejected** lists an impossible water level and a late message.
3. With **Flash flood** selected, press **Suggest area**. A corridor appears along the river with a people estimate and six sites, including Carver General Hospital. Press **Issue warning**. It appears under **Warnings** as active.
4. Select **Severe thunderstorm** and press **Suggest area**. Each site now shows about how many minutes until the storm arrives.
5. Press **Draw area**, click four corners on the map in order, and read the numbers for your own shape. Press **Finish drawing**, then **Cancel** on the flood warning to withdraw it.

## Why it is built this way

- PostGIS does the spatial work (intersections, areas in square metres, buffers), so the numbers on screen and the published GeoJSON come from one source.
- The suggested area is a starting point made by a stated rule. The forecaster issues it, redraws it or ignores it.
- Each incoming reading is checked before it is stored. A sensor spike or a late message is listed with its reason and never moves the map.
- The server refuses areas that cross themselves, fall outside the region, are too large, or repeat an active warning.

## Technical details

- React 18, TypeScript and Leaflet, built with Vite. No outside map tiles.
- Python 3.11 and FastAPI REST API (`/docs`), PostgreSQL 15 with PostGIS, parameterised SQL.
- Active warnings are served as GeoJSON at `/api/warnings.geojson`.
- One Docker image with its own database, or set `DATABASE_URL` to use another. Data resets on restart and visitors share it.
- Tests: pytest against a real PostGIS database and Vitest for the screen logic, both run in CI.
- `deploy/` holds Kubernetes manifests and an Argo CD application. They show how it would ship to a cluster such as EKS and have not been applied to one.
- Not included: sign-in, real weather feeds, cloud infrastructure code, a formal accessibility audit. People are estimated as if spread evenly over each county.

```sh
docker build -t storm-warning-impact-map . && docker run -p 8080:8080 storm-warning-impact-map
```
