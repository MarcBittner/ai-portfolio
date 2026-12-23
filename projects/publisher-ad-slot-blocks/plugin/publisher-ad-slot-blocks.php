<?php
/**
 * Plugin Name: Publisher Ad Slot Blocks
 * Description: Gutenberg blocks for ad slots that hold their space, and section-aware story links.
 * Version: 1.0.0
 * Requires PHP: 8.1
 */

defined( 'ABSPATH' ) || exit;

require __DIR__ . '/src/slots.php';
require __DIR__ . '/src/stories.php';

add_action(
	'init',
	function () {
		wp_register_script( 'asb-editor', plugins_url( 'blocks/editor.js', __FILE__ ), array( 'wp-blocks', 'wp-element', 'wp-block-editor', 'wp-components', 'wp-server-side-render' ), '1.0.0', true );
		register_block_type( __DIR__ . '/blocks/ad-slot' );
		register_block_type( __DIR__ . '/blocks/more-stories' );
	}
);

/** The visitor's bench settings arrive in the query string; every value goes through the slot rules. */
function asb_request( string $key ) {
	return isset( $_GET[ $key ] ) && is_string( $_GET[ $key ] ) ? sanitize_text_field( wp_unslash( $_GET[ $key ] ) ) : null;
}

add_action(
	'wp_enqueue_scripts',
	function () {
		wp_enqueue_script( 'asb-auction', plugins_url( 'auction.js', __FILE__ ), array(), '1.0.0', true );
		wp_enqueue_script( 'asb-slots', plugins_url( 'slots.js', __FILE__ ), array( 'jquery', 'asb-auction' ), '1.0.0', true );
		wp_localize_script(
			'asb-slots',
			'asbConfig',
			array(
				'timeout' => asb_timeout_ms( asb_request( 'timeout' ) ),
				'floor'   => asb_floor( asb_request( 'floor' ) ),
				'reserve' => '0' !== asb_request( 'reserve' ),
			)
		);
	}
);
