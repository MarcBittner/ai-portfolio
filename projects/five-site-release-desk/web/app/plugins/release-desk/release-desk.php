<?php
/**
 * Plugin Name: Release desk
 * Description: Checks a change against all five sites before it reaches production.
 */

require __DIR__ . '/src/Checks.php';
require __DIR__ . '/src/Desk.php';

add_action(
	'init',
	function () {
		register_post_type(
			'fsr_site',
			array(
				'label'   => 'Sites',
				'public'  => false,
				'show_ui' => true,
			)
		);
	}
);

add_filter(
	'timber/twig/environment/options',
	function ( $options ) {
		$options['strict_variables'] = true;
		return $options;
	}
);

add_action(
	'rest_api_init',
	function () {
		$desk = function () {
			$sites = array();
			foreach ( get_posts( array( 'post_type' => 'fsr_site', 'numberposts' => -1, 'orderby' => 'menu_order', 'order' => 'ASC' ) ) as $post ) {
				$sites[ $post->post_name ] = json_decode( get_post_meta( $post->ID, 'fsr_content', true ), true );
			}
			$views  = get_theme_root() . '/five-sites/views/';
			$render = fn( $file, $context ) => \Timber\Timber::compile( $file, $context );
			return new FiveSites\Desk( $sites, require dirname( __DIR__, 4 ) . '/data/releases.php', $views, $render );
		};
		$route = function ( $path, $method, $handler ) {
			register_rest_route(
				'release-desk/v1',
				$path,
				array(
					'methods'             => $method,
					'callback'            => $handler,
					// Read-only checks over sample content; nothing is stored.
					'permission_callback' => '__return_true',
				)
			);
		};
		$run   = function ( WP_REST_Request $request, string $action ) use ( $desk ) {
			$result = $desk()->$action( (string) $request['change'], (bool) $request['fixed'] );
			return $result ?? new WP_Error( 'unknown_change', 'No such change.', array( 'status' => 404 ) );
		};
		$route( '/changes', 'GET', fn() => $desk()->changes() );
		$route( '/check', 'POST', fn( $request ) => $run( $request, 'check' ) );
		$route( '/release', 'POST', fn( $request ) => $run( $request, 'release' ) );
	}
);
