<?php defined( 'ABSPATH' ) || exit; ?>
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Theme Update Keeper: update a WordPress theme without losing the edits</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Crect width='16' height='16' rx='4' fill='%230f5c45'/%3E%3Cpath d='M4 8l3 3 5-6' stroke='white' stroke-width='2' fill='none'/%3E%3C/svg%3E">
<link rel="stylesheet" href="<?php echo esc_url( "$at/app.css?v=$ver" ); ?>">
</head>
<body>
<header>
	<div class="wrap">
		<div class="titles">
			<h1>Update the theme, keep the client's edits</h1>
			<p>For a developer who takes over a WordPress site that somebody edited straight in the parent theme. The update deletes those edits. Waiting leaves a known security hole open. This tool moves the edits into a child theme and checks the result.</p>
		</div>
		<button id="reset" class="quiet">Reset sample data</button>
	</div>
</header>
<main class="wrap">
	<div id="problem" role="alert" hidden></div>
	<nav id="tabs" aria-label="Screens"></nav>
	<div id="top"></div>
	<section id="seen" hidden>
		<h2>What visitors see</h2>
		<p class="soft">Three pages from the WordPress behind this screen, with the same products and three different themes.<span class="swipe"> Swipe sideways to compare them.</span></p>
		<div class="shops" id="shops"></div>
	</section>
	<div id="view"><p class="wait">Reading the theme…</p></div>
</main>
<footer class="wrap">The shop, its theme and its products are invented. Your choices stay in this browser. A file you paste is read as text: it is not saved and not run.</footer>
<script type="module" src="<?php echo esc_url( "$at/app.js?v=$ver" ); ?>"></script>
</body>
</html>
