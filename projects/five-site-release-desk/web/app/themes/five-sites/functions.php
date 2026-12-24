<?php
\Timber\Timber::init();
\Timber\Timber::$dirname = array( 'views' );

add_action(
	'wp_enqueue_scripts',
	function () {
		wp_enqueue_style( 'five-sites', get_stylesheet_uri(), array(), '1' );
		wp_enqueue_script( 'five-sites', get_stylesheet_directory_uri() . '/desk.js', array(), '1', true );
		wp_localize_script( 'five-sites', 'deskApi', array( 'root' => esc_url_raw( rest_url( 'release-desk/v1' ) ) ) );
	}
);
