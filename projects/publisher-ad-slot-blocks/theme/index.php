<!doctype html>
<html <?php language_attributes(); ?>>
<head>
<meta charset="<?php bloginfo( 'charset' ); ?>">
<meta name="viewport" content="width=device-width, initial-scale=1">
<?php wp_head(); ?>
</head>
<body <?php body_class(); ?>>
<?php wp_body_open(); ?>
<a class="skip" href="#story">Skip to the story</a>
<header class="masthead"><div class="wrap"><a href="<?php echo esc_url( home_url( '/' ) ); ?>"><?php bloginfo( 'name' ); ?></a></div></header>
<main class="wrap" id="story">
<?php
if ( is_front_page() ) {
	query_posts( array( 'name' => 'derby-goes-to-penalties', 'post_type' => 'post' ) );
}
while ( have_posts() ) :
	the_post();
	?>
	<article>
		<?php
		require __DIR__ . '/bench.php';
		?>
		<h1><?php the_title(); ?></h1>
		<p class="byline"><?php echo esc_html( get_the_category()[0]->name ?? '' ); ?> · <?php echo esc_html( get_the_date() ); ?></p>
		<?php the_content(); ?>
	</article>
<?php endwhile; ?>
</main>
<footer><div class="wrap">A demo. The publication, stories, bidders and prices are invented.</div></footer>
<?php wp_footer(); ?>
</body>
</html>
