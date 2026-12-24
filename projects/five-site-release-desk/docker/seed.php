<?php
// Runs once at image build: installs WordPress and loads the sample sites.
define( 'WP_INSTALLING', true );
$_SERVER['HTTP_HOST'] = 'localhost';
require '/srv/web/wp/wp-load.php';
require_once ABSPATH . 'wp-admin/includes/upgrade.php';
require_once ABSPATH . 'wp-admin/includes/plugin.php';

wp_install( 'Five-site release desk', 'desk', 'desk@example.com', false, '', wp_generate_password( 40 ) );
activate_plugin( 'release-desk/release-desk.php' );
switch_theme( 'five-sites' );
update_option( 'permalink_structure', '/%postname%/' );

$order = 0;
foreach ( require '/srv/data/sites.php' as $slug => $site ) {
	$id = wp_insert_post( array( 'post_type' => 'fsr_site', 'post_status' => 'publish', 'post_name' => $slug, 'post_title' => $site['name'], 'menu_order' => $order++ ) );
	update_post_meta( $id, 'fsr_content', wp_slash( wp_json_encode( $site ) ) );
}
