# Revit parameter check and batch fix

Paste a Revit schedule export (or use the made-up sample), run five rules, tick the fixes and download a change list. An add-in applies that list to the model.

- `src/`: ASP.NET Core 8 Web API and the rules, with no Revit dependency. `web/` is the page it serves.
- `addin/`: C# `IExternalCommand` for Revit 2025. Applies the change list in one transaction and skips values edited since the export. It compiles against the API reference assemblies; put the build output and `ParamCheck.addin` in `%AppData%\Autodesk\Revit\Addins\2025`.
- `scripts/Check-Exports.ps1`: checks a folder of exports and writes a findings file beside each.
- `tests/`: xUnit.

The naming prefixes and door ratings are an example project standard, not a building code. Uploaded text is checked in memory and not stored.

```
dotnet test tests/ParamCheck.Tests
dotnet build addin/ParamCheck.Revit -c Release
docker build -t revit-parameter-check-desk .
```

The container listens on `PORT` (8080).
