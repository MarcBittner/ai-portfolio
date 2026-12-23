<?php
$page = $GLOBALS['gate_page'] ?? null;
$hero = $page ? get_post_meta($page->ID, 'gate_hero', true) : [];
?><!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title><?php echo esc_html($page ? $page->post_title : 'Page not found'); ?> | Helmstack</title>
<?php wp_head(); ?>
</head>
<body>
<header><a href="/platform/"><strong>Helmstack</strong></a><nav><a href="/platform/">Platform</a> · <a href="/">Back to the launch check</a></nav></header>
<main>
<h1><?php echo esc_html($page ? $page->post_title : 'Page not found'); ?></h1>
<?php if ($hero) : ?>
<img class="hero" alt="Cluster usage chart" src="/wp-content/themes/helmstack/hero.svg"<?php echo empty($hero['lazy']) ? ' fetchpriority="high"' : ' loading="lazy"'; ?><?php echo empty($hero['unsized']) ? ' width="728" height="240"' : ''; ?>>
<?php endif; ?>
<?php echo $page ? apply_filters('the_content', $page->post_content) : '<p>Nothing lives at this address.</p>'; ?>
</main>
<footer>Helmstack is an invented company.</footer>
<?php wp_footer(); ?>
</body>
</html>
