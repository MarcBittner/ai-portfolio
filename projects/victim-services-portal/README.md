# victim-services-portal

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://victim-services-portal-demo.tanglement.dev

![a victim's case page showing the accused has been released](docs/screenshot.png)

A crime victim needs to know whether the accused is still in custody, when the next hearing is, and what happened to their compensation claim. This portal shows all three in English or Spanish, takes a new claim, and tells the victim at once when the jail reports a release. An advocate reviews claims on a second screen. All people and cases are invented.

## Try it

1. Press **Reset sample data**. You are signed in as Maria Reyes, case VS-0142, and the accused is **In custody**.
2. Under **File a compensation claim**, set **Expense type** to Counselling, **Amount in dollars** to 450, and press **Submit claim**. Claim VC-1042 appears as *Received*, with an update for Maria.
3. Press **Advocate desk**, then **Send custody update**. The page reports *Victims notified: 2* and the plugin trace shows what ran.
4. In the row for VC-1042 press **In review**, then **Approved**. Then press **Run query** to read the claim records with FetchXML.
5. Press **My case**, then **Español**. The page shows *Liberado* (released), and the claim updates in Spanish.

## Why it is built this way

- The rules live in plugins on the data layer, not in the pages. A claim with a bad amount, a wrong date or someone else's case is refused however it arrives.
- A custody change from the jail feed goes through the same update path as any other, so the notices cannot be skipped. A repeated message sends nothing.
- The claim form is drawn from a content type definition with its labels in both languages. Adding a field or a language does not mean a new page.
- Accessibility is built into the markup: a skip link, a label on every field, visible focus, announced results, and the page language set to match the text.

## Technical details

- C#, ASP.NET Core 8 MVC with Razor views, Bootstrap 5, jQuery AJAX for the claim form. Services and plugins are wired by dependency injection.
- The data layer is a small in-memory stand-in for Microsoft Dataverse written for this demo: create, update and retrieve, pre-validation, pre-operation and post-operation plugin stages, and a subset of FetchXML (conditions, nested filters, order, top). It does not use the Dataverse SDK, and no Dynamics 365 or CMS product is involved.
- XML input is parsed with document type definitions switched off. Forms carry anti-forgery tokens.
- xUnit tests cover the plugin rules, the claim workflow, the custody feed, FetchXML, the Spanish page's labels and the anti-forgery check.
- Not included: sign-in (the person picker stands in for it), a database, sending email or text messages, and a formal accessibility audit. Data resets on restart, and visitors share it.

```sh
docker build -t victim-services-portal . && docker run -p 8080:8080 victim-services-portal
```
