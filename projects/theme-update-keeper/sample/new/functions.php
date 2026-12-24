<?php
/**
 * Harbor theme functions.
 */

function harbor_setup() {
	add_theme_support( 'title-tag' );
	add_theme_support( 'post-thumbnails' );
}
add_action( 'after_setup_theme', 'harbor_setup' );

function harbor_styles() {
	wp_enqueue_style( 'harbor', get_stylesheet_uri(), array(), '2.0' );
}
add_action( 'wp_enqueue_scripts', 'harbor_styles' );

if ( ! function_exists( 'harbor_products_per_page' ) ) {
	function harbor_products_per_page( $query ) {
		if ( $query->is_main_query() && ! is_admin() ) {
			$query->set( 'posts_per_page', 3 );
		}
	}
}
add_action( 'pre_get_posts', 'harbor_products_per_page' );
