# sitecore-contentful-migration-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://sitecore-contentful-migration-desk-demo.tanglement.dev

![dry run screen with five failing checks](docs/screenshot.png)

A team moving a website from Sitecore to Contentful has to move the content and the React components that show it, and must not lose anything on the way. This desk converts a Sitecore export into Contentful content models and entries, lists what would break, and compares each page before and after. Import stays blocked until every check passes. The site and its content are invented.

## Try it

1. Press **Reset**. The **Dry run** tab shows **1 of 6 checks pass** and **2 of 6 pages match**.
2. In **Choose a type** pick **Short text**. In **Point the link at…** pick **Claims guide**. In **Describe the picture** type a few words and press **Save alt text**. Press every **Use en-US as fallback** button. The screen shows **6 of 6 checks pass** and **6 of 6 pages match**.
3. Open **Field mapping** and set **Promo Card Theme** to **Leave out**. Open **Dry run**: the last check fails with **Styling classes differ**. Set the field back to **Short text**.
4. Open **Compare pages** and pick **/winter-sports-cover (en-US)**. The Sitecore components are on one side and the Contentful components on the other.
5. Open **Import** and press **Import into environment** twice. The first run reports **12 created**, the second **12 unchanged**. **Download import file** saves the same content as JSON.

## Why it is built this way

- Pages are compared by rendering both component sets and reading the output, so a lost link or class is caught even when every field copied across.
- Record ids come from the Sitecore item ids, so a migration can be run again without creating duplicates.
- A person decides anything the source does not settle, such as where a dead link should go. The code never guesses.
- The checks are written as acceptance criteria and the API enforces them. A greyed-out button is only a convenience.

## Technical details

- TypeScript throughout. React 18 and Vite in the browser, a plain Node HTTP server behind it.
- Rich text is built with `@contentful/rich-text-types` and rendered with `@contentful/rich-text-react-renderer`.
- `src/source` holds the export, `src/migrate` the mapping, conversion and checks, `src/render` the old and new components and the page comparison.
- The server keeps no state. Decisions and the imported environment live in the browser tab.
- Tests: Vitest covers rich text conversion, the planted faults, the page comparison, repeat imports and the API.
- Not included: a connection to a real Contentful space or Sitecore instance, media upload, and publishing. The import file follows the Contentful export layout but has not been loaded into a space, and its media addresses are placeholders.

```sh
docker build -t sitecore-contentful-migration-desk . && docker run -p 8080:8080 sitecore-contentful-migration-desk
```
