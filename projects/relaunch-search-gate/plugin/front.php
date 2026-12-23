<?php
// Serves the redesigned site, its redirects, robots.txt, sitemap and the desk.

defined('ABSPATH') || exit;

remove_action('template_redirect', 'redirect_canonical');
remove_action('template_redirect', 'wp_old_slug_redirect');
foreach (['rsd_link', 'wlwmanifest_link', 'wp_generator', 'wp_shortlink_wp_head', 'rel_canonical', 'rest_output_link_wp_head', 'wp_oembed_add_discovery_links', 'print_emoji_detection_script', 'wp_resource_hints'] as $gate_head) {
    remove_action('wp_head', $gate_head, $gate_head === 'print_emoji_detection_script' ? 7 : ($gate_head === 'wp_resource_hints' ? 2 : 10));
}
remove_action('wp_head', 'feed_links', 2);
remove_action('wp_head', 'feed_links_extra', 3);
remove_action('wp_head', 'wp_robots', 1);
remove_action('wp_print_styles', 'print_emoji_styles');
add_filter('show_admin_bar', '__return_false');
add_filter('style_loader_src', 'wp_make_link_relative');
add_filter('script_loader_src', 'wp_make_link_relative');

function gate_request_path(): string
{
    return (string) parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH);
}

function gate_robots_txt(): string
{
    $out = "User-agent: *\nDisallow: /wp-admin/\n";
    foreach (get_option('gate_blocked_bots', []) as $bot) {
        $out .= "\nUser-agent: $bot\nDisallow: /\n";
    }
    return $out . "\nSitemap: " . GATE_ORIGIN . "/sitemap.xml\n";
}

function gate_sitemap_xml(): string
{
    $out = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">';
    foreach (get_posts(['post_type' => 'page', 'numberposts' => -1]) as $p) {
        if (get_post_meta($p->ID, 'gate_in_sitemap', true)) {
            $out .= '<url><loc>' . esc_url(GATE_ORIGIN . get_post_meta($p->ID, 'gate_path', true)) . '</loc></url>';
        }
    }
    return $out . '</urlset>';
}

add_action('parse_request', function () {
    global $wpdb;
    // REST calls arrive as ?rest_route= on "/", so they must pass through.
    if (isset($_GET['rest_route']) || is_admin()) {
        return;
    }
    $path = gate_request_path();

    if ($path === '/health') {
        $ok = (bool) gate_page_by_path('/platform/');
        status_header($ok ? 200 : 503);
        wp_send_json(['ok' => $ok]);
    }
    if ($path === '/robots.txt') {
        header('Content-Type: text/plain; charset=utf-8');
        exit(gate_robots_txt());
    }
    if ($path === '/sitemap.xml') {
        header('Content-Type: application/xml; charset=utf-8');
        exit(gate_sitemap_xml());
    }
    if ($path === '/') {
        status_header(200);
        include __DIR__ . '/desk.php';
        exit;
    }

    $table = gate_table('redirects');
    $rule = $wpdb->get_row($wpdb->prepare("SELECT target, status FROM $table WHERE source = %s", $path));
    if ($rule) {
        status_header((int) $rule->status);
        header('Location: ' . $rule->target);
        exit;
    }

    $page = gate_page_by_path($path);
    status_header($page ? 200 : 404);
    $GLOBALS['gate_page'] = $page;
    include get_template_directory() . '/index.php';
    exit;
});
