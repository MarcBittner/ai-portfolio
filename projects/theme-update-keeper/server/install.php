<?php
/** Runs once while the image is built: installs WordPress and the invented shop. */
define( 'WP_INSTALLING', true );
$_SERVER['HTTP_HOST'] = 'localhost';
require '/var/www/html/wp-load.php';
require ABSPATH . 'wp-admin/includes/upgrade.php';
wp_install( 'Dockside Pottery', 'nobody', 'nobody@example.invalid', false, '', wp_generate_password( 40 ) );

foreach ( get_posts( array( 'post_type' => 'any', 'numberposts' => -1, 'post_status' => 'any' ) ) as $p ) {
	wp_delete_post( $p->ID, true );
}
$items = array(
	array( 'Speckled soup bowl', '$28', 'Ines' ), array( 'Tall mug, sea green', '$24', 'Rolf' ), array( 'Bud vase', '$19', 'Ines' ),
	array( 'Serving dish, oval', '$62', 'Mara' ), array( 'Espresso cup, pair', '$30', 'Rolf' ), array( 'Salt pig', '$26', 'Mara' ),
	array( 'Planter, small', '$34', 'Ines' ), array( 'Butter dish', '$41', 'Rolf' ),
);
foreach ( $items as $i => list( $title, $price, $maker ) ) {
	wp_insert_post( array(
		'post_title' => $title, 'post_status' => 'publish', 'post_date' => gmdate( 'Y-m-d H:i:s', 1767225600 - 3600 * $i ),
		'meta_input' => array( 'price' => $price, 'maker' => $maker ),
	) );
}
update_option( 'blogdescription', '' );
update_option( 'default_comment_status', 'closed' );
update_option( 'permalink_structure', '/%postname%/' );
update_option( 'active_plugins', array( 'theme-update-keeper/theme-update-keeper.php' ) );
switch_theme( 'harbor-live' );
wp_clear_scheduled_hook( 'wp_version_check' );
echo 'installed with ', wp_count_posts()->publish, " products\n";
