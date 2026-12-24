<?php
/**
 * Plugin Name: Theme Update Keeper
 * Description: Finds edits made straight in a theme, moves them into a child theme and checks the result on the running site.
 * Version: 1.0.0
 * Requires PHP: 8.2
 */

declare(strict_types=1);

namespace ThemeKeeper;

defined( 'ABSPATH' ) || exit;

spl_autoload_register(
	static function ( string $c ): void {
		if ( str_starts_with( $c, __NAMESPACE__ . '\\' ) ) {
			$file = __DIR__ . '/src/' . substr( $c, strlen( __NAMESPACE__ ) + 1 ) . '.php';
			if ( is_file( $file ) ) {
				require $file;
			}
		}
	}
);

add_action( 'rest_api_init', array( Rest::class, 'register' ) );
add_action( 'template_redirect', array( Screen::class, 'show' ), 1 );
