<?php
declare(strict_types=1);

namespace ThemeKeeper;

/** The tool itself, shown at the root of the site. Previews of the shop pass through to their theme. */
final class Screen {
	public static function show(): void {
		if ( defined( 'KEEPER_PREVIEW' ) ) {
			return;
		}
		$path = (string) wp_parse_url( $_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH );
		if ( '/' !== $path && '/index.php' !== $path ) {
			status_header( 404 );
		} else {
			status_header( 200 );
		}
		header( 'Content-Type: text/html; charset=utf-8' );
		header( 'Cache-Control: no-cache' );
		header( "Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'" );
		$at  = plugins_url( 'assets', dirname( __DIR__ ) . '/plugin.php' );
		$ver = '1.0.0-' . filemtime( dirname( __DIR__ ) . '/assets/app.js' );
		require dirname( __DIR__ ) . '/assets/screen.php';
		exit;
	}
}
