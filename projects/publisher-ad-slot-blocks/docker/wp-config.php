<?php
$table_prefix = 'wp_';
$https        = 'https' === ( $_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '' );
if ( $https ) {
	$_SERVER['HTTPS'] = 'on';
}
$host = preg_replace( '/[^A-Za-z0-9.:\-]/', '', $_SERVER['HTTP_HOST'] ?? 'localhost' );
define( 'WP_HOME', ( $https ? 'https://' : 'http://' ) . $host );
define( 'WP_SITEURL', WP_HOME );
foreach ( array( 'AUTH_KEY', 'SECURE_AUTH_KEY', 'LOGGED_IN_KEY', 'NONCE_KEY', 'AUTH_SALT', 'SECURE_AUTH_SALT', 'LOGGED_IN_SALT', 'NONCE_SALT' ) as $k ) {
	define( $k, hash( 'sha256', $k . trim( (string) file_get_contents( '/var/www/salt' ) ) ) );
}
define( 'DB_NAME', 'wp' );
define( 'DB_USER', 'wp' );
define( 'DB_PASSWORD', 'wp' );
define( 'DB_HOST', 'localhost' );
define( 'DISALLOW_FILE_MODS', true );
define( 'WP_HTTP_BLOCK_EXTERNAL', true );
define( 'DISABLE_WP_CRON', true );
if ( ! defined( 'ABSPATH' ) ) {
	define( 'ABSPATH', __DIR__ . '/' );
}
require_once ABSPATH . 'wp-settings.php';
