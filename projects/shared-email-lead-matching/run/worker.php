<?php
/** What the system's scheduler would call. The clock is moved on by clearing waiting times between rounds. */
$_SERVER['HTTP_HOST'] = '127.0.0.1:8098';
require $argv[1] . '/wp-load.php';
global $wpdb;
$table = lm_table();
for ($round = 0; $round < 200 && lm_store()->waiting() > 0; $round++) {
    do_action('lm_send');
    $wpdb->query("UPDATE $table SET next_try_at = 0 WHERE status = 'queued'");
    usleep(50000);
}
