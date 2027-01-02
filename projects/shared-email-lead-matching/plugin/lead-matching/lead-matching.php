<?php
/**
 * Plugin Name: Lead Matching
 * Description: A call-request form that stores each press once and never writes one person over another.
 * Version: 1.0.0
 * Requires PHP: 8.2
 */

defined('ABSPATH') || exit;

foreach (['normalizer', 'press-identity', 'person-matcher', 'db', 'store', 'salesforce-client', 'sender', 'rest', 'form', 'admin'] as $part) {
    require_once __DIR__ . "/includes/class-$part.php";
}

function lm_table(): string
{
    global $wpdb;
    return $wpdb->prefix . 'lm_requests';
}

function lm_store(): LeadMatching\Store
{
    global $wpdb;
    return new LeadMatching\Store(new LeadMatching\WpdbDb($wpdb), lm_table());
}

function lm_rule(): string
{
    $rule = get_option('lm_rule', 'name');
    return in_array($rule, LeadMatching\PersonMatcher::RULES, true) ? $rule : 'name';
}

function lm_transport(string $method, string $url, string $body): array
{
    $answer = wp_remote_request($url, ['method' => $method, 'body' => $body, 'timeout' => 10, 'headers' => ['Content-Type' => 'application/json']]);
    if (is_wp_error($answer)) {
        return [0, $answer->get_error_message()];
    }
    return [(int) wp_remote_retrieve_response_code($answer), wp_remote_retrieve_body($answer)];
}

/** The worker. WP-Cron calls it; so can the system's scheduler (see the project README). */
function lm_send(): void
{
    $url = defined('LM_SALESFORCE_URL') ? LM_SALESFORCE_URL : 'http://127.0.0.1:8099';
    $after = apply_filters('lm_after_send', null);
    (new LeadMatching\Sender(lm_store(), new LeadMatching\SalesforceClient($url, 'lm_transport'), lm_rule(), $after))->run(100);
}

function lm_activate(): void
{
    global $wpdb;
    require_once ABSPATH . 'wp-admin/includes/upgrade.php';
    $table = lm_table();
    $charset = $wpdb->get_charset_collate();
    $text = '';
    foreach (LeadMatching\PressIdentity::FIELDS as $name) {
        $text .= "$name varchar(255) NOT NULL DEFAULT '',\n";
    }
    dbDelta("CREATE TABLE $table (
id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
submission_id char(36) NOT NULL,
content_hash char(64) NOT NULL,
created_at datetime NOT NULL,
{$text}status varchar(10) NOT NULL DEFAULT 'queued',
attempts int(11) NOT NULL DEFAULT 0,
next_try_at bigint(20) NOT NULL DEFAULT 0,
locked_until bigint(20) NOT NULL DEFAULT 0,
lock_token varchar(32) NOT NULL DEFAULT '',
last_error varchar(190) NOT NULL DEFAULT '',
refused_field varchar(60) NOT NULL DEFAULT '',
entry_key char(36) DEFAULT NULL,
verdict varchar(10) NOT NULL DEFAULT '',
maybe_keys text NOT NULL DEFAULT '',
why varchar(255) NOT NULL DEFAULT '',
PRIMARY KEY  (id),
UNIQUE KEY submission_id (submission_id),
KEY status (status),
KEY entry_key (entry_key)
) $charset;");
    dbDelta("CREATE TABLE {$table}_lock (
name varchar(20) NOT NULL,
locked_until bigint(20) NOT NULL DEFAULT 0,
PRIMARY KEY  (name)
) $charset;");
    if (!wp_next_scheduled('lm_send')) {
        wp_schedule_event(time(), 'lm_every_minute', 'lm_send');
    }
}

add_filter('cron_schedules', fn ($s) => $s + ['lm_every_minute' => ['interval' => 60, 'display' => 'Every minute']]);
add_action('lm_send', 'lm_send');
register_activation_hook(__FILE__, 'lm_activate');
register_deactivation_hook(__FILE__, fn () => wp_clear_scheduled_hook('lm_send'));
add_action('rest_api_init', ['LeadMatching\\Rest', 'register']);
add_shortcode('lead_request_form', ['LeadMatching\\Form', 'render']);
add_action('admin_init', ['LeadMatching\\Admin', 'settings']);
add_action('admin_menu', ['LeadMatching\\Admin', 'menu']);
