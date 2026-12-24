# Five-Site Release Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://five-site-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-8.3-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![WordPress](https://img.shields.io/badge/WordPress-Bedrock-21759B?logo=wordpress&logoColor=white)](https://roots.io/bedrock/)
[![Timber](https://img.shields.io/badge/Twig-Timber-8cae3a)](https://timber.github.io/docs/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A web team runs a company site and four supporting sites from one codebase. A change that looks
fine on the main site can break one of the others. This app tests each change request on all five
before it can be released.

**Live demo: [five-site-release-desk-demo.tanglement.dev](https://five-site-release-desk-demo.tanglement.dev)**

All sites, content, packages and CRM fields are invented.

![A new hero component blocked because three of five sites fail the Twig render](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/five-site-release-desk/docs/main.webp)

## Try it

1. Press **New hero with image and button**, then **Test on all five sites**. Three sites fail: two have no alt text, and one has no button in its content, so Twig stops.
2. Under **Rendered preview**, pick a **Site** to see its hero and lead form as rendered.
3. Press **Apply the fix and test again**. The template now has a fallback and a condition, and all sites pass.
4. Press **Release to production** to see the release steps and the pages to purge from the page cache.
5. Try **Move /apps to /marketplace** to find redirect loops, **Ask for company size on lead forms** for rejected CRM entries, and **Monthly plugin update** for a broken Composer constraint.

## What it does

| Part | What it checks |
|---|---|
| Twig render | Renders the hero and form templates with each site's content, then looks for missing alt text and empty links |
| Form to CRM | Maps a sample lead to CRM properties and validates the values |
| Redirects | Follows each rule to find loops, chains and missing destinations |
| Composer lock | Tests each package's version constraints against the lock |
| Release | Lists the steps and the cached pages to purge, per site |

## Why it is built this way

- **Templates are rendered, not read.** Timber compiles the proposed Twig file with strict variables on, so a missing content key is an error with a line number. It does not check layout or styling.
- **The server decides whether a release is allowed.** The release route runs the checks again, so a disabled button is not the only guard. It plans a release and deploys nothing.
- **Version rules are Composer's own.** `composer/semver` decides whether a locked version satisfies a constraint. It reads a sample lock, not the lock that builds this app.
- **One codebase, different content.** The five sites share templates and differ in their content, so a failure points at the site that lacks something. This is one WordPress install holding five content sets, not a multisite network.

![Three redirect loops on the marketplace site after moving an address](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/five-site-release-desk/docs/redirects.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|REST| P[release-desk plugin]
  P --> S[(Sites as a custom post type, SQLite)]
  P --> T[Timber and Twig templates]
  P --> C[CRM map, redirect and lock checks]
```

## Stack

| Layer | Choice |
|---|---|
| CMS | WordPress on a Bedrock layout, installed with Composer |
| Templates | Timber 2 and Twig 3 |
| Code | PHP 8.3 plugin and theme, plain JavaScript, CSS |
| Data | SQLite through the SQLite database integration plugin |
| Tests | PHP rule tests and an HTTP test against the built container |

## Run it

Needs Docker.

```bash
docker build -t release-desk .
docker run -p 8080:8080 release-desk
```

Then open `http://localhost:8080`. `bash ci.sh` is run by the repository's test runner, which also builds the image.

## Technical details

- **Layout:** `config/application.php` and `config/environments/` hold settings for development, staging and production. WordPress core lives in `web/wp`, and our code in `web/app`.
- **REST routes:** `release-desk/v1/changes`, `/check` and `/release`. They read sample content and store nothing, so visitors cannot affect each other.
- **Locked doors:** login, admin, XML-RPC and the users route answer 403. File changes are disabled.
- **Data:** the image installs WordPress and loads the five sites at build time. `composer.lock` pins the packages.
- **Not included:** a real CRM, real deployments, page caching, Redis and a block editor. The release plan is a list to follow.
