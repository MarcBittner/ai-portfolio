# launch-page-preflight

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://launch-page-preflight-demo.tanglement.dev

![launch page preflight screen](docs/screenshot.png)

A web team has to publish a product launch page today. It looks fine, but one sign-up field never reaches Salesforce, the form is not tracked, and the button is hard to read. This demo finds those faults before the page goes live, proposes each fix for a person to approve, and blocks publishing until a test sign-up arrives complete. The pages, product and people are invented.

## Try it

1. Press **Reset sample data**. The status reads **5 blockers** and the failing checks are listed first under **Pre-launch QA**.
2. Press **Send test lead**. The **Test lead receipt** shows that **Job role** was dropped and no analytics event fired.
3. On each failing row press **Suggest fix**, read the before and after, then **Apply fix**. The status changes to **Checks pass, lead not tested**.
4. Press **Send test lead** again. All fields arrive and the event **generate_lead** fires.
5. Press **Publish**, then **Open live page**. Press **Phone** under **Preview** to see the narrow layout.

## Why it is built this way

- The page is a list of components, not free HTML, so every check reads the content directly and every fix changes one named setting.
- A test sign-up is required as well as passing checks, because a form can look right and still lose data. Any edit clears the result.
- A fix is never applied on its own. The reader sees the old and new value first.
- A draft from a language model is used only if it passes the same length rule as the check. Otherwise a plain rule writes it, and the screen says which one did.

## Technical details

- JavaScript throughout: a Node HTTP server with no dependencies, plain HTML and CSS in the browser. Published pages are at `/p/<page>`.
- Components: hero, code sample, button, lead form. Checks cover search metadata, headings, alt text, contrast (WCAG formula), links, analytics event names and form field mapping.
- The test lead follows the shape of a Salesforce web-to-lead post. Nothing is sent to Salesforce, and the analytics event is recorded on screen only.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the rules write every draft.
- Tests (`npm test`): the planted faults, the fixes, dropped fields, contrast, escaping, the draft fallback and the publish gate over HTTP.
- Not included: sign-in, storage (data resets on restart and visitors share it), adding or reordering components, a real CMS connection.

```sh
docker build -t launch-page-preflight . && docker run -p 8080:8080 launch-page-preflight
```
