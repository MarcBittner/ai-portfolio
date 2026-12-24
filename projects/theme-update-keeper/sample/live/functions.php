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
	wp_enqueue_style( 'harbor', get_stylesheet_uri(), array(), '1.4' );
}
add_action( 'wp_enqueue_scripts', 'harbor_styles' );

function harbor_products_per_page( $query ) {
	if ( $query->is_main_query() && ! is_admin() ) {
		$query->set( 'posts_per_page', 6 );
	}
}
add_action( 'pre_get_posts', 'harbor_products_per_page' );

function shop_free_delivery_from() {
	return 60;
}
add_filter( 'shop_free_delivery_from', 'shop_free_delivery_from' );
