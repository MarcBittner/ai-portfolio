<?php
add_action(
	'after_setup_theme',
	function () {
		add_theme_support( 'title-tag' );
		add_theme_support( 'html5', array( 'script', 'style' ) );
	}
);
add_action( 'wp_enqueue_scripts', fn() => wp_enqueue_style( 'slot-bench-news', get_stylesheet_uri(), array(), '1.0.0' ) );
add_action(
	'wp_head',
	function () {
		if ( is_singular() ) {
			printf( '<meta name="description" content="%s">' . "\n", esc_attr( wp_strip_all_tags( get_the_excerpt( get_queried_object_id() ) ) ) );
		}
	},
	5
);
