<?php
define('WP_INSTALLING', true);
$_SERVER['HTTP_HOST'] = '127.0.0.1:8098';
require $argv[1] . '/wp-load.php';
require_once ABSPATH . 'wp-admin/includes/upgrade.php';
require_once ABSPATH . 'wp-admin/includes/plugin.php';
wp_install('Sample shop', 'admin', 'nobody@example.com', false, '', bin2hex(random_bytes(12)));
$done = activate_plugin('lead-matching/lead-matching.php');
if (is_wp_error($done)) {
    fwrite(STDERR, $done->get_error_message() . "\n");
    exit(1);
}
wp_insert_post(['post_title' => 'Ask for a call', 'post_name' => 'ask', 'post_type' => 'page', 'post_status' => 'publish', 'post_content' => '[lead_request_form]']);
