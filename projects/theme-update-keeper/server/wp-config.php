<?php
define( 'DB_NAME', 'wp' );
define( 'DB_USER', 'wp' );
define( 'DB_PASSWORD', '' );
define( 'DB_HOST', 'localhost:/tmp/mysql.sock' );
define( 'DB_CHARSET', 'utf8mb4' );
define( 'DB_COLLATE', '' );
$table_prefix = 'wp_';

define( 'KEEPER_PORT', getenv( 'PORT' ) ?: '8080' );
$host  = $_SERVER['HTTP_HOST'] ?? 'localhost';
$host  = preg_match( '/^[a-z0-9.-]+(:\d+)?$/i', $host ) ? $host : 'localhost';
$https = 'https' === ( $_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '' );
if ( $https ) {
	$_SERVER['HTTPS'] = 'on';
}
define( 'WP_HOME', ( $https ? 'https://' : 'http://' ) . $host );
define( 'WP_SITEURL', WP_HOME );

// There is no sign-in. Fresh keys at each start mean that no cookie from anywhere else can be valid.
foreach ( array( 'AUTH_KEY', 'SECURE_AUTH_KEY', 'LOGGED_IN_KEY', 'NONCE_KEY', 'AUTH_SALT', 'SECURE_AUTH_SALT', 'LOGGED_IN_SALT', 'NONCE_SALT' ) as $k ) {
	define( $k, hash( 'sha256', $k . ( is_readable( '/tmp/keys' ) ? file_get_contents( '/tmp/keys' ) : random_bytes( 32 ) ) ) );
}
define( 'DISABLE_WP_CRON', true );
define( 'AUTOMATIC_UPDATER_DISABLED', true );
define( 'DISALLOW_FILE_MODS', true );
define( 'WP_HTTP_BLOCK_EXTERNAL', true );
define( 'WP_ACCESSIBLE_HOSTS', '127.0.0.1' ); // The check asks this same server for its own pages.
define( 'WP_MEMORY_LIMIT', '64M' );
define( 'WP_DEBUG', false );

defined( 'ABSPATH' ) || define( 'ABSPATH', __DIR__ . '/' );
require_once ABSPATH . 'wp-settings.php';
