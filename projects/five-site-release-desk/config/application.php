<?php
use Roots\WPConfig\Config;
use function Env\env;

$root = dirname( __DIR__ );

define( 'WP_ENV', env( 'WP_ENV' ) ?: 'production' );

$https = 'https' === ( $_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '' );
if ( $https ) {
	$_SERVER['HTTPS'] = 'on';
}
$host = preg_replace( '/[^A-Za-z0-9.:\-]/', '', $_SERVER['HTTP_HOST'] ?? 'localhost' );
$home = env( 'WP_HOME' ) ?: ( $https ? 'https://' : 'http://' ) . $host;

Config::define( 'WP_HOME', $home );
Config::define( 'WP_SITEURL', "$home/wp" );
Config::define( 'CONTENT_DIR', '/app' );
Config::define( 'WP_CONTENT_DIR', "$root/web/app" );
Config::define( 'WP_CONTENT_URL', "$home/app" );

Config::define( 'DB_DIR', env( 'DB_DIR' ) ?: "$root/db/" );
Config::define( 'DB_FILE', 'wp.sqlite' );
Config::define( 'DB_NAME', 'wp' );
Config::define( 'DB_USER', '' );
Config::define( 'DB_PASSWORD', '' );
Config::define( 'DB_HOST', '' );
$table_prefix = 'wp_';

foreach ( array( 'AUTH_KEY', 'SECURE_AUTH_KEY', 'LOGGED_IN_KEY', 'NONCE_KEY', 'AUTH_SALT', 'SECURE_AUTH_SALT', 'LOGGED_IN_SALT', 'NONCE_SALT' ) as $key ) {
	Config::define( $key, env( $key ) ?: hash( 'sha256', $key . trim( (string) @file_get_contents( "$root/salt" ) ) ) );
}

Config::define( 'AUTOMATIC_UPDATER_DISABLED', true );
Config::define( 'DISABLE_WP_CRON', true );
Config::define( 'DISALLOW_FILE_EDIT', true );
Config::define( 'DISALLOW_FILE_MODS', true );
Config::define( 'WP_HTTP_BLOCK_EXTERNAL', true );
Config::define( 'WP_DEFAULT_THEME', 'five-sites' );

require __DIR__ . '/environments/' . basename( WP_ENV ) . '.php';

Config::apply();

if ( ! defined( 'ABSPATH' ) ) {
	define( 'ABSPATH', "$root/web/wp/" );
}
