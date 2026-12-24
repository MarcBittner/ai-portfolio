<!doctype html>
<html <?php language_attributes(); ?>>
<head>
<meta charset="<?php bloginfo( 'charset' ); ?>">
<meta name="viewport" content="width=device-width, initial-scale=1">
<?php wp_head(); ?>
</head>
<body <?php body_class(); ?>>
<?php wp_body_open(); ?>
<p class="notice" style="margin:0;padding:8px;text-align:center;background:#f3e3d3">
	Free delivery from $<?php echo esc_html( apply_filters( 'shop_free_delivery_from', 100 ) ); ?>
</p>
<header class="site-header">
	<div class="wrap">
		<p class="site-name"><?php bloginfo( 'name' ); ?></p>
		<?php get_search_form(); ?>
	</div>
</header>
<main class="wrap">
