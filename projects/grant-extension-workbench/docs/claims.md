# Claims

- "A public grants office must not award more than a program holds, or let the person who keyed in an application approve it." | src/Grants.Plugins/ApproveAwardApi.cs | `dotnet test tests/Grants.Tests`, budget and author scenarios
- "A refused approval leaves no half-written award." | src/Grants.Web/Platform.cs Transaction | `dotnet test`, scenario "refused and nothing is written"
- "Ten scenarios run against fresh sample data" | src/Grants.Web/Checks.cs | `dotnet test`, Every_scenario_passes asserts 10
