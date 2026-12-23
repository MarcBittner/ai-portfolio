<?php

defined('ABSPATH') || exit;

/** Only one crawl at a time: each crawl needs a second web worker. */
function gate_locked(callable $work)
{
    $lock = fopen(get_temp_dir() . 'search-gate.lock', 'c');
    for ($i = 0; !flock($lock, LOCK_EX | LOCK_NB); $i++) {
        if ($i >= 40) {
            return new WP_Error('busy', 'Another visitor is running a check. Try again in a moment.', ['status' => 429]);
        }
        usleep(250000);
    }
    try {
        return $work();
    } catch (RuntimeException $e) {
        return new WP_Error('crawl', $e->getMessage(), ['status' => 502]);
    } finally {
        flock($lock, LOCK_UN);
    }
}

function gate_state(): array
{
    global $wpdb;
    $report = get_option('gate_report') ?: null;
    $table = gate_table('log');
    $log = $wpdb->get_results("SELECT bot, SUM(hits) AS requests, SUM(CASE WHEN status = 403 THEN hits ELSE 0 END) AS refused, MAX(CASE WHEN status = 200 THEN day ELSE 0 END) AS last_ok FROM $table GROUP BY bot", ARRAY_A);
    $by_bot = array_column($log, null, 'bot');
    $blocked = get_option('gate_blocked_bots', []);
    $bots = [];
    foreach (GATE_BOTS as $bot => $purpose) {
        $bots[] = [
            'bot' => $bot,
            'purpose' => $purpose,
            'requests' => (int) ($by_bot[$bot]['requests'] ?? 0),
            'refused' => (int) ($by_bot[$bot]['refused'] ?? 0),
            'days_since_read' => 14 - (int) ($by_bot[$bot]['last_ok'] ?? 0),
            'allowed' => !in_array($bot, $blocked, true),
        ];
    }
    return ['report' => $report, 'bots' => $bots, 'launched' => (bool) get_option('gate_launched')];
}

function gate_apply_fix(string $code, array $url): void
{
    global $wpdb;
    $table = gate_table('redirects');
    if (in_array($code, ['missing', 'temporary', 'chain'], true)) {
        $wpdb->delete($table, ['source' => $url['old']]);
        $wpdb->insert($table, ['source' => $url['old'], 'target' => $url['new'], 'status' => 301]);
        return;
    }
    $page = gate_page_by_path($url['new']);
    $id = $page->ID;
    if ($code === 'noindex') {
        update_post_meta($id, 'gate_noindex', '');
    } elseif ($code === 'canonical') {
        update_post_meta($id, 'gate_canonical', '');
    } elseif ($code === 'sitemap') {
        update_post_meta($id, 'gate_in_sitemap', '1');
    } elseif ($code === 'hero') {
        update_post_meta($id, 'gate_hero', ['ok' => true]);
    } elseif ($code === 'schema' && gate_pages()[$url['new']]['schema'] === 'FAQPage') {
        kses_remove_filters();
        wp_update_post(['ID' => $id, 'post_content' => wp_slash($page->post_content . '<!-- wp:search-gate/faq /-->')]);
    } elseif ($code === 'schema') {
        update_post_meta($id, 'gate_schema', gate_pages()[$url['new']]['schema']);
    } elseif ($code === 'orphan') {
        $hub = gate_page_by_path('/platform/');
        kses_remove_filters();
        $link = '<p><a href="' . esc_url($url['new']) . '">' . esc_html($page->post_title) . '</a></p>';
        wp_update_post(['ID' => $hub->ID, 'post_content' => wp_slash($hub->post_content . $link)]);
    }
}

function gate_change(callable $change)
{
    return gate_locked(function () use ($change) {
        $error = $change();
        if (is_wp_error($error)) {
            return $error;
        }
        gate_run_audit();
        return gate_state();
    });
}

add_action('rest_api_init', function () {
    // Public on purpose: a shared sandbox of invented data that anyone may reset.
    $route = fn(string $path, string $method, callable $cb) => register_rest_route('gate/v1', $path, ['methods' => $method, 'callback' => $cb, 'permission_callback' => '__return_true']);

    $route('/state', 'GET', fn() => gate_state());
    $route('/audit', 'POST', fn() => gate_change(fn() => null));
    $route('/reset', 'POST', fn() => gate_locked(function () {
        gate_seed();
        return gate_state();
    }));
    $route('/fix', 'POST', fn(WP_REST_Request $r) => gate_change(function () use ($r) {
        $report = get_option('gate_report') ?: ['rows' => []];
        foreach ($report['rows'] as $row) {
            if ($row['old'] === $r['url'] && in_array($r['code'], array_column($row['faults'], 'code'), true)) {
                delete_option('gate_launched');
                gate_apply_fix((string) $r['code'], $row);
                return null;
            }
        }
        return new WP_Error('gone', 'That fault is no longer listed.', ['status' => 409]);
    }));
    $route('/bot', 'POST', fn(WP_REST_Request $r) => gate_change(function () use ($r) {
        $bot = (string) $r['bot'];
        if (!isset(GATE_BOTS[$bot])) {
            return new WP_Error('bot', 'Unknown crawler.', ['status' => 400]);
        }
        $blocked = array_diff(get_option('gate_blocked_bots', []), [$bot]);
        if (!rest_sanitize_boolean($r['allowed'])) {
            $blocked[] = $bot;
        }
        update_option('gate_blocked_bots', array_values($blocked));
        delete_option('gate_launched');
        return null;
    }));
    $route('/launch', 'POST', fn() => gate_change(function () {
        $report = gate_run_audit();
        $faults = array_sum(array_map(fn($row) => count($row['faults']), $report['rows'])) + count($report['blocked_answer_bots']);
        if ($faults) {
            return new WP_Error('blocked', "Launch refused: $faults faults are still open.", ['status' => 409]);
        }
        update_option('gate_launched', 1);
        return null;
    }));
});
