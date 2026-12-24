<?php
// Healthy means that the page can be served: PHP answers and the database has the shop in it.
mysqli_report( MYSQLI_REPORT_OFF );
$db = @new mysqli( null, 'wp', '', 'wp', 0, '/tmp/mysql.sock' );
$ok = ! $db->connect_errno && $db->query( 'SELECT 1 FROM wp_posts LIMIT 1' );
http_response_code( $ok ? 200 : 503 );
header( 'Content-Type: application/json' );
header( 'Cache-Control: no-store' );
echo $ok ? '{"status":"ok"}' : '{"status":"starting"}';
