<?php defined('ABSPATH') || exit; ?><!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Relaunch search check</title>
<link rel="stylesheet" href="/wp-content/plugins/search-gate/assets/desk.css">
</head>
<body>
<header>
<h1>The new website is ready to launch. Which pages will lose search and AI traffic?</h1>
<p>A redesigned WordPress site for an invented cloud management and Kubernetes optimisation company. Press <b>Run crawl</b> to check every address the old site had.</p>
<div class="bar">
<button id="audit" class="primary">Run crawl</button>
<button id="launch">Approve launch</button>
<button id="reset">Reset</button>
</div>
<p id="status" role="status"></p>
</header>
<main>
<section id="summary" class="cards" hidden></section>
<section>
<h2>Old addresses</h2>
<div id="urls" class="scroll"><p class="empty">Nothing checked yet.</p></div>
</section>
<section>
<h2>AI and search crawlers</h2>
<p>Server log, last 14 days. Answer engines must be able to read the site to cite it. Whether training crawlers may is a business choice.</p>
<div id="bots" class="scroll"></div>
<details><summary>robots.txt as served</summary><pre id="robots">Run the crawl first.</pre></details>
</section>
</main>
<script src="/wp-content/plugins/search-gate/assets/desk.js"></script>
</body>
</html>
