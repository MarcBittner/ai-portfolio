<?php
require __DIR__ . '/../plugin/rules.php';

$failed = 0;
function check(string $name, bool $ok): void
{
    global $failed;
    echo ($ok ? 'ok   ' : 'FAIL ') . $name . "\n";
    $failed += $ok ? 0 : 1;
}
$codes = fn(array $faults) => array_column($faults, 'code');

$good = gate_parse_page('<html><head><link rel="canonical" href="' . GATE_ORIGIN . '/a/"><script type="application/ld+json">{"@type":"Article"}</script></head><body><main><a href="/b/">b</a><a href="https://elsewhere.test/c/">c</a><img class="hero" width="1" height="1"></main></body></html>');
check('parser reads canonical, schema and internal links only', $good['canonical'] === GATE_ORIGIN . '/a/' && $good['schema'] === ['Article'] && $good['links'] === ['/b/']);
$sitemap = [GATE_ORIGIN . '/a/'];
check('a healthy moved page has no fault', gate_check_url([[301, '/old/'], [200, '/a/']], $good, 'Article', $sitemap, ['/a/']) === []);
check('a 404 is one fault', $codes(gate_check_url([[404, '/old/']], null, 'Article', $sitemap, [])) === ['missing']);
check('a 302 is flagged', $codes(gate_check_url([[302, '/old/'], [200, '/a/']], $good, '', $sitemap, ['/a/'])) === ['temporary']);
check('two redirects are a chain', $codes(gate_check_url([[301, '/x/'], [301, '/y/'], [200, '/a/']], $good, '', $sitemap, ['/a/'])) === ['chain']);

$bad = gate_parse_page('<html><head><meta name="robots" content="NOINDEX"><link rel="canonical" href="https://staging.test/a/"></head><body><main><img class="hero" loading="lazy"></main></body></html>');
check('every page fault is reported', $codes(gate_check_url([[200, '/a/']], $bad, 'FAQPage', [], [])) === ['noindex', 'canonical', 'schema', 'sitemap', 'orphan', 'hero']);

$robots = "User-agent: *\nDisallow: /wp-admin/\n\nUser-agent: GPTBot\nUser-agent: CCBot\nDisallow: /\n";
check('a named group blocks its bots', gate_robots_blocks($robots, 'gptbot') && gate_robots_blocks($robots, 'CCBot'));
check('other bots follow the star group', !gate_robots_blocks($robots, 'Googlebot'));
check('disallow all applies to unnamed bots', gate_robots_blocks("User-agent: *\nDisallow: /", 'Googlebot'));

exit($failed ? 1 : 0);
