<?php

defined('ABSPATH') || exit;

const GATE_BOTS = [
    'Googlebot' => 'search',
    'bingbot' => 'search',
    'OAI-SearchBot' => 'answers',
    'PerplexityBot' => 'answers',
    'Claude-SearchBot' => 'answers',
    'GPTBot' => 'training',
    'CCBot' => 'training',
];

/** The old site's addresses, as its sitemap and analytics would list them. */
const GATE_OLD_URLS = [
    ['old' => '/kubernetes-optimization/', 'new' => '/platform/rightsizing/', 'visits' => 5400, 'ai' => 610],
    ['old' => '/cloud-management-platform/', 'new' => '/platform/', 'visits' => 3900, 'ai' => 240],
    ['old' => '/pricing/', 'new' => '/pricing/', 'visits' => 2700, 'ai' => 130],
    ['old' => '/blog/rightsizing-guide/', 'new' => '/blog/rightsizing-guide/', 'visits' => 2100, 'ai' => 480],
    ['old' => '/faq/', 'new' => '/faq/', 'visits' => 1200, 'ai' => 350],
    ['old' => '/governance/', 'new' => '/platform/governance/', 'visits' => 950, 'ai' => 90],
    ['old' => '/self-service/', 'new' => '/platform/self-service/', 'visits' => 800, 'ai' => 40],
    ['old' => '/demo/', 'new' => '/demo/', 'visits' => 640, 'ai' => 20],
];

function gate_pages(): array
{
    return [
        '/platform/' => ['title' => 'Hybrid cloud management platform', 'schema' => 'SoftwareApplication', 'hero' => [], 'body' =>
            '<p>Self-service provisioning, governance and automation across private and public clouds.</p>'
            . '<ul><li><a href="/platform/rightsizing/">Kubernetes right-sizing</a></li><li><a href="/platform/self-service/">Self-service catalogue</a></li>'
            . '<li><a href="/pricing/">Pricing</a></li><li><a href="/blog/rightsizing-guide/">Right-sizing guide</a></li><li><a href="/faq/">Questions</a></li></ul>'],
        '/platform/rightsizing/' => ['title' => 'Kubernetes right-sizing', 'schema' => 'SoftwareApplication', 'hero' => ['lazy' => true, 'unsized' => true], 'body' =>
            '<p>Helmstack Rightsize learns how each workload behaves and sets CPU and memory requests to match.</p><p><a href="/demo/">Book a demo</a></p>'],
        '/platform/self-service/' => ['title' => 'Self-service catalogue', 'schema' => 'SoftwareApplication', 'hero' => [], 'body' =>
            '<p>Teams order approved environments without opening a ticket. Policy is applied at the time of the order.</p>'],
        '/platform/governance/' => ['title' => 'Cloud governance', 'schema' => 'SoftwareApplication', 'hero' => [], 'body' =>
            '<p>Budgets, tags and approval rules that hold across every cloud account.</p>'],
        '/pricing/' => ['title' => 'Pricing', 'schema' => '', 'hero' => [], 'noindex' => true, 'body' =>
            '<p>Priced per managed node. Estimate the saving first.</p><!-- wp:search-gate/savings /-->'],
        '/blog/rightsizing-guide/' => ['title' => 'A guide to right-sizing workloads', 'schema' => 'Article', 'hero' => [], 'canonical' => 'https://staging.helmstack.example/blog/rightsizing-guide/', 'body' =>
            '<p>Start from a week of real usage, set requests near the 95th percentile, and keep memory headroom.</p><p><a href="/platform/rightsizing/">How the product does it</a></p>'],
        '/faq/' => ['title' => 'Questions', 'schema' => 'FAQPage', 'hero' => [], 'body' => '<p>What buyers ask before a trial.</p>'],
        '/demo/' => ['title' => 'Book a demo', 'schema' => '', 'hero' => [], 'body' => '<p>A 30 minute walk through your own clusters.</p>'],
    ];
}

function gate_table(string $name): string
{
    global $wpdb;
    return $wpdb->prefix . 'gate_' . $name;
}

function gate_seed(): void
{
    global $wpdb;
    $redirects = gate_table('redirects');
    $log = gate_table('log');
    $wpdb->query("CREATE TABLE IF NOT EXISTS $redirects (source VARCHAR(190) PRIMARY KEY, target VARCHAR(190) NOT NULL, status INT NOT NULL)");
    $wpdb->query("CREATE TABLE IF NOT EXISTS $log (day INT NOT NULL, bot VARCHAR(40) NOT NULL, path VARCHAR(190) NOT NULL, status INT NOT NULL, hits INT NOT NULL)");
    $wpdb->query("DELETE FROM $redirects");
    $wpdb->query("DELETE FROM $log");

    foreach ([['/cloud-management-platform/', '/platform/', 302], ['/governance/', '/platform/governance/', 301], ['/self-service/', '/platform/self-service/', 301]] as $r) {
        $wpdb->insert($redirects, ['source' => $r[0], 'target' => $r[1], 'status' => $r[2]]);
    }

    mt_srand(7);
    $weight = ['Googlebot' => 9, 'bingbot' => 4, 'OAI-SearchBot' => 5, 'PerplexityBot' => 3, 'Claude-SearchBot' => 2, 'GPTBot' => 6, 'CCBot' => 2];
    $wpdb->query('BEGIN');
    foreach ($weight as $bot => $w) {
        for ($day = 1; $day <= 14; $day++) {
            foreach (GATE_OLD_URLS as $u) {
                $hits = intdiv($w * mt_rand(1, 6), 6);
                // The answer engines were refused on the staging copy from day 9.
                $status = ($day >= 9 && in_array($bot, ['OAI-SearchBot', 'PerplexityBot'], true)) ? 403 : 200;
                if ($hits) {
                    $wpdb->insert($log, ['day' => $day, 'bot' => $bot, 'path' => $u['old'], 'status' => $status, 'hits' => $hits]);
                }
            }
        }
    }
    $wpdb->query('COMMIT');
    mt_srand();

    foreach (get_posts(['post_type' => 'page', 'post_status' => 'any', 'numberposts' => -1]) as $p) {
        wp_delete_post($p->ID, true);
    }
    foreach (gate_pages() as $path => $page) {
        // Seeded markup is ours; keep the block comments and links exactly as written.
        kses_remove_filters();
        $id = wp_insert_post(['post_type' => 'page', 'post_status' => 'publish', 'post_title' => $page['title'], 'post_content' => $page['body']]);
        update_post_meta($id, 'gate_path', $path);
        update_post_meta($id, 'gate_schema', $page['schema'] === 'FAQPage' || $path === '/platform/self-service/' ? '' : $page['schema']);
        update_post_meta($id, 'gate_noindex', !empty($page['noindex']) ? '1' : '');
        update_post_meta($id, 'gate_canonical', $page['canonical'] ?? '');
        update_post_meta($id, 'gate_hero', $path === '/platform/' || $path === '/platform/rightsizing/' ? ($page['hero'] ?: ['ok' => true]) : []);
        update_post_meta($id, 'gate_in_sitemap', $path === '/platform/self-service/' ? '' : '1');
    }

    update_option('gate_blocked_bots', ['OAI-SearchBot', 'PerplexityBot', 'CCBot']);
    delete_option('gate_launched');
    delete_option('gate_report');
}

function gate_page_by_path(string $path): ?WP_Post
{
    $found = get_posts(['post_type' => 'page', 'meta_key' => 'gate_path', 'meta_value' => $path, 'numberposts' => 1]);
    return $found[0] ?? null;
}
