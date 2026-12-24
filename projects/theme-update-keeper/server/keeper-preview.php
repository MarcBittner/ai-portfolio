<?php
/**
 * Must-use plugin: shows the sample shop with one of its three themes, chosen per request.
 *
 * The visitor picks from fixed names. No text a visitor sends reaches these themes, because one of them has a hole on purpose.
 */

declare(strict_types=1);

register_theme_directory( WP_CONTENT_DIR . '/keeper-built' );

( static function (): void {
	$site = $_GET['keeper_site'] ?? null;
	if ( null === $site ) {
		return;
	}
	$child = is_string( $site ) && preg_match( '/^child-[0-9a-f]{12}$/', $site ) && is_dir( WP_CONTENT_DIR . "/keeper-built/$site" );
	if ( ! $child && 'today' !== $site && 'update' !== $site ) {
		status_header( 404 );
		header( 'Content-Type: text/plain; charset=utf-8' );
		header( 'Cache-Control: private, no-store' );
		exit( 'This preview is gone. Build the child theme again.' );
	}
	$probe = isset( $_GET['keeper_probe'] );
	$_GET  = array();
	$_POST = array();
	if ( $probe ) {
		$_GET['s'] = '"><i class="probe">';
	}
	$_REQUEST = $_GET;

	define( 'KEEPER_PREVIEW', true );
	$template   = 'today' === $site ? 'harbor-live' : 'harbor';
	$stylesheet = $child ? $site : $template;
	add_filter( 'pre_option_template', static fn() => $template );
	add_filter( 'pre_option_stylesheet', static fn() => $stylesheet );
	add_filter( 'pre_option_template_root', static fn() => '/themes' );
	add_filter( 'pre_option_stylesheet_root', static fn() => $child ? '/keeper-built' : '/themes' );
	add_filter( 'pre_site_transient_theme_roots', static fn() => array( 'harbor' => '/themes', 'harbor-live' => '/themes', $stylesheet => $child ? '/keeper-built' : '/themes' ) );
	add_filter( 'redirect_canonical', '__return_false' );
	add_action( 'send_headers', static function (): void {
		header( "Content-Security-Policy: sandbox; default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; form-action 'none'; base-uri 'none'; frame-ancestors 'self'" );
		header( 'Cache-Control: private, no-store' );
	} );
} )();

// Nothing but the tool's own routes is open.
add_filter( 'rest_authentication_errors', static function ( $r ) {
	$route = $GLOBALS['wp']->query_vars['rest_route'] ?? '';
	return str_starts_with( (string) $route, '/keeper/v1/' ) ? $r : new WP_Error( 'closed', 'Not open.', array( 'status' => 404 ) );
} );
add_filter( 'xmlrpc_enabled', '__return_false' );
add_filter( 'show_admin_bar', '__return_false' );
remove_action( 'wp_head', 'print_emoji_detection_script', 7 );
remove_action( 'wp_print_styles', 'print_emoji_styles' );
remove_action( 'wp_enqueue_scripts', 'wp_enqueue_emoji_styles' );
add_filter( 'wp_speculation_rules_configuration', '__return_null' );
