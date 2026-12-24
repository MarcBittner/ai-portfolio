# Theme Update Keeper

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://theme-update-keeper-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![WordPress](https://img.shields.io/badge/WordPress-21759B?logo=wordpress&logoColor=white)](https://wordpress.org/)
[![MariaDB](https://img.shields.io/badge/MariaDB-003545?logo=mariadb&logoColor=white)](https://mariadb.org/)

A client's WordPress site was edited straight in the purchased theme. The theme update closes a security
hole, and it also deletes those edits. This app finds the edits, moves each one into a child theme, and
checks on a running shop that the edits are there and the hole is closed.

**Live demo: [theme-update-keeper-demo.tanglement.dev](https://theme-update-keeper-demo.tanglement.dev)**

The shop, its theme and its products are invented.

![The shop today, after a plain update and with the child theme, above the list of eight edits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/theme-update-keeper/docs/screenshot.png)

## Try it

1. The first screen shows the shop **Today** and **After a plain update**. The update loses 8 of 8 edits: the colour, the delivery bar, the makers' names and more. Press **Go to the** 2 open decisions.
2. The new version renamed the button class, so the client's round corners would hit nothing. Press **Move it to** .button.
3. The client changed the search box, and the author fixed a hole in the same line. Press **Keep our lines**, then **Build the child theme and check the shop**. The edits are back, and so is the hole.
4. Press **Change the search box decision**, then **Combine both changes**, and build again. Now 8 of 8 edits are on the shop and the search box is closed.
5. Press **Download the child theme**, or open **Your own file** and press **Example:** Shopify section and **Find the edits**.

## Screens

| Screen | What it does |
|---|---|
| This shop | Three live previews, the edits with their new place, the open decisions, and the finished child theme |
| Your own file | Compares three versions of one PHP file, `style.css` or Liquid file that you paste, and writes the result |

## Why it is built this way

- **A copied file brings the old hole along.** The usual shortcut is to copy the edited template into a child theme. Here an own copy starts from the new version and gets the edit merged in. When both sides changed the same line, a person decides, with the finished lines shown under each button.
- **An own copy is the last resort.** An added block moves to a hook if the new version fires one at that spot. A changed function moves to the child's `functions.php` if the parent lets a child replace it, or is unhooked and hooked again. A block that reads a variable of its template stays in a copy, because a hook would not know the variable.
- **The proof is the page.** The check installs the child theme in the WordPress behind the screen, loads the shop, and looks for each edit in the page source and the stylesheets. It also searches for a harmless tag and looks whether it comes back as an element. It does not compare pictures, and it knows only this one hole.
- **A CSS rename is a guess.** The app proposes the new class whose rule looks most like the old one. A person confirms it, because a rule with a similar look can belong to something else.

![The search box decision: the shipped, edited and new lines, and what each button would write](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/theme-update-keeper/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  A[Theme as shipped] --> D[Find the edits]
  B[Theme as it runs] --> D
  N[New version] --> P[Choose a place for each edit]
  D --> P
  P --> Q[Open decisions]
  Q --> C[Write the child theme]
  P --> C
  C --> W[Install in WordPress]
  W --> K[Load the shop and look]
```

## Stack

| Layer | Choice |
|---|---|
| Tool | A WordPress plugin in PHP, with REST routes |
| Merge | Own three-way merge by line, then by word inside a line; PHP is read with PHP's own tokenizer |
| Shop | WordPress, Apache and MariaDB in one container |
| Screen | PHP template, CSS and JavaScript without a build step |
| Tests | PHPUnit, with merge cases worked out by hand and requests to the running shop |

## Run it

Needs Docker, PHP 8.2 or newer, and Composer.

```bash
cd projects/theme-update-keeper
docker build -t theme-update-keeper .
docker run -d -p 8080:8080 theme-update-keeper
sh test.sh
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a pasted file is read as text. It is not saved, installed or run. Decisions stay in the browser.
- **Security:** one sample theme has a hole on purpose. The previews throw away what a visitor sends, and run in a sandbox without scripts. WordPress login, admin and standard REST routes answer 404.
- **Restart:** the database is copied fresh from the image at each start. The browser sends the decisions again.
- **Load:** checks run one at a time. A second browser waits and asks again.
- **Limits:** 100,000 characters and 3,000 lines a file. `style.css` is compared value by value, other stylesheets are not. Changed comments are not reported. An animation or a font rule moves as a whole. A namespace or `use` line in `functions.php` has to be copied by hand. Shopify has no child themes, so a Liquid file is merged into the new version. Its tags and schema JSON are checked, but Shopify itself is not asked.
- **Not included:** block themes, plugin edits, JavaScript files, database settings, and a connection to a live site.
