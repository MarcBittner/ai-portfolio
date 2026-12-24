# Claims

- "The rules are data." | src/WeatherGateway/Program.cs:7 | live: Publish changed revision in memory; read Gateway.Publish
- "Permission is checked before the rate limit." | src/WeatherGateway/Gateway.cs:33 | live: 403 on Observations; dotnet test passed
- "The old version keeps its shape." | src/WeatherGateway/Program.cs:35 | read; dotnet test passed
- "**Review mark:** a site is under review when the mean rain error of the last 6 hours is above 2 mm." | src/WeatherGateway/Weather.cs:9 | live: Cedar Bluff 2.9 mm under-review
- "Counts and alerts cover the last 15 minutes of up to 500 stored calls." | src/WeatherGateway/Telemetry.cs:7 | read
- "The answer is 200, with 4 of 5 calls left this minute." | src/WeatherGateway/gateway.json:8 | live: 200, 4 of 5 calls left
- "The answers turn to 429 with a retry time, and an alert appears." | src/WeatherGateway/Gateway.cs:41 | live: 429, retry after 58 s, rate limit alert

## Not run

- none: live steps walked; `dotnet test` and `dotnet run` run here (port 5000).

## Pictures

pending

## Unsure

none
