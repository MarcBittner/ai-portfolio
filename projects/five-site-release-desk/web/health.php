<?php
require __DIR__ . '/wp/wp-load.php';
$ok = 5 === count( get_posts( array( 'post_type' => 'fsr_site', 'numberposts' => -1 ) ) );
http_response_code( $ok ? 200 : 503 );
header( 'Content-Type: application/json' );
echo wp_json_encode( array( 'status' => $ok ? 'ok' : 'starting' ) );
