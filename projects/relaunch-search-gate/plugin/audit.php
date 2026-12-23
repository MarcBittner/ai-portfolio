<?php

defined('ABSPATH') || exit;

/** One request to this same server, without following redirects. */
function gate_fetch(string $path): array
{
    $port = (int) (getenv('PORT') ?: 8080);
    $res = wp_remote_get("http://127.0.0.1:$port$path", ['redirection' => 0, 'timeout' => 15, 'user-agent' => 'SearchGateAudit/1.0']);
    if (is_wp_error($res)) {
        throw new RuntimeException('The crawl could not fetch ' . $path);
    }
    return [
        'status' => (int) wp_remote_retrieve_response_code($res),
        'location' => (string) wp_remote_retrieve_header($res, 'location'),
        'body' => (string) wp_remote_retrieve_body($res),
    ];
}

function gate_run_audit(): array
{
    $cache = [];
    $get = function (string $path) use (&$cache) {
        return $cache[$path] ??= gate_fetch($path);
    };

    $robots = $get('/robots.txt')['body'];
    preg_match_all('#<loc>([^<]+)</loc>#', $get('/sitemap.xml')['body'], $m);
    $sitemap = $m[1];

    $crawl = [];
    $linked = [];
    foreach (array_keys(gate_pages()) as $path) {
        $res = $get($path);
        if ($res['status'] === 200) {
            $crawl[$path] = gate_parse_page($res['body']);
            $linked = array_merge($linked, array_diff($crawl[$path]['links'], [$path]));
        }
    }

    $schema = array_map(fn($p) => $p['schema'], gate_pages());
    $rows = [];
    foreach (GATE_OLD_URLS as $u) {
        $path = $u['old'];
        $hops = [];
        for ($i = 0; $i < 5; $i++) {
            $res = $get($path);
            $hops[] = [$res['status'], $path];
            if ($res['status'] < 300 || $res['status'] >= 400) {
                break;
            }
            $path = parse_url($res['location'], PHP_URL_PATH) ?: '/';
        }
        $page = $res['status'] === 200 ? gate_parse_page($res['body']) : null;
        $rows[] = $u + [
            'status' => implode(' → ', array_column($hops, 0)),
            'faults' => gate_check_url($hops, $page, $schema[$u['new']] ?? '', $sitemap, $linked),
        ];
        // A lost address still has a destination page: list its faults now, not after the redirect exists.
        if ($page === null && isset($crawl[$u['new']])) {
            $last = count($rows) - 1;
            $rows[$last]['faults'] = array_merge($rows[$last]['faults'], gate_check_url([[200, $u['new']]], $crawl[$u['new']], $schema[$u['new']] ?? '', $sitemap, $linked));
        }
    }

    $blocked = [];
    foreach (GATE_BOTS as $bot => $purpose) {
        if ($purpose !== 'training' && gate_robots_blocks($robots, $bot)) {
            $blocked[] = $bot;
        }
    }

    $report = ['rows' => $rows, 'blocked_answer_bots' => $blocked, 'robots' => $robots, 'fetched' => count($cache)];
    update_option('gate_report', $report);
    return $report;
}
