<?php
require __DIR__ . '/wp-load.php';
$ok = WP_Block_Type_Registry::get_instance()->is_registered( 'asb/ad-slot' ) && get_page_by_path( 'derby-goes-to-penalties', OBJECT, 'post' );
http_response_code( $ok ? 200 : 503 );
header( 'Content-Type: application/json' );
echo wp_json_encode( array( 'status' => $ok ? 'ok' : 'starting' ) );
