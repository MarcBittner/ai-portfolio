<?php
// Pure functions only: tests/rules_test.php loads this file without WordPress.

const GATE_ORIGIN = 'https://www.helmstack.example';

/** Reads what a crawler reads from one HTML document. */
function gate_parse_page(string $html): array
{
    $doc = new DOMDocument();
    libxml_use_internal_errors(true);
    $doc->loadHTML('<?xml encoding="utf-8"?>' . $html);
    libxml_clear_errors();
    $x = new DOMXPath($doc);

    $canonical = $x->query('//link[@rel="canonical"]/@href')->item(0)?->nodeValue ?? '';
    $robots = strtolower($x->query('//meta[@name="robots"]/@content')->item(0)?->nodeValue ?? '');

    $types = [];
    foreach ($x->query('//script[@type="application/ld+json"]') as $node) {
        $data = json_decode($node->textContent, true);
        if (is_array($data) && isset($data['@type'])) {
            $types[] = $data['@type'];
        }
    }

    $links = [];
    foreach ($x->query('//main//a/@href') as $href) {
        $path = parse_url($href->nodeValue, PHP_URL_PATH);
        if ($path && str_starts_with($href->nodeValue, '/')) {
            $links[] = $path;
        }
    }

    $hero = [];
    $img = $x->query('//img[contains(@class,"hero")]')->item(0);
    if ($img instanceof DOMElement) {
        if (strtolower($img->getAttribute('loading')) === 'lazy') {
            $hero[] = 'lazy';
        }
        if (!$img->getAttribute('width') || !$img->getAttribute('height')) {
            $hero[] = 'unsized';
        }
    }

    return [
        'canonical' => $canonical,
        'noindex' => str_contains($robots, 'noindex'),
        'schema' => $types,
        'links' => array_values(array_unique($links)),
        'hero' => $hero,
    ];
}

/** True when robots.txt stops this user agent from fetching the site root. */
function gate_robots_blocks(string $robots, string $agent): bool
{
    $groups = [];
    $agents = [];
    $in_rules = false;
    foreach (preg_split('/\R/', $robots) as $line) {
        $line = trim(preg_replace('/#.*/', '', $line));
        if (!preg_match('/^([A-Za-z-]+)\s*:\s*(.*)$/', $line, $m)) {
            continue;
        }
        [$key, $value] = [strtolower($m[1]), trim($m[2])];
        if ($key === 'user-agent') {
            if ($in_rules) {
                $agents = [];
                $in_rules = false;
            }
            $agents[] = strtolower($value);
        } elseif ($key === 'disallow' || $key === 'allow') {
            $in_rules = true;
            foreach ($agents as $a) {
                $groups[$a][] = [$key, $value];
            }
        }
    }
    $rules = $groups[strtolower($agent)] ?? $groups['*'] ?? [];
    $blocked = in_array(['disallow', '/'], $rules, true);
    return $blocked && !in_array(['allow', '/'], $rules, true);
}

/**
 * Faults for one address the old site had.
 *
 * @param array $hops  [[status, path], ...] in the order a crawler meets them
 * @param ?array $page gate_parse_page() of the final 200 response
 */
function gate_check_url(array $hops, ?array $page, string $needs_schema, array $sitemap, array $linked): array
{
    [$status, $final] = end($hops);
    if ($status !== 200 || $page === null) {
        return [['code' => 'missing', 'text' => 'Old address returns "page not found"', 'fix' => 'Add a permanent redirect']];
    }
    $faults = [];
    $redirects = array_slice($hops, 0, -1);
    if (count($redirects) > 1) {
        $faults[] = ['code' => 'chain', 'text' => 'Reached through ' . count($redirects) . ' redirects in a row', 'fix' => 'Redirect in one step'];
    } elseif ($redirects && !in_array($redirects[0][0], [301, 308], true)) {
        $faults[] = ['code' => 'temporary', 'text' => "Redirect is temporary ({$redirects[0][0]}), so ranking is not passed on", 'fix' => 'Make it permanent'];
    }
    if ($page['noindex']) {
        $faults[] = ['code' => 'noindex', 'text' => 'Page tells search engines not to index it', 'fix' => 'Allow indexing'];
    }
    if ($page['canonical'] !== GATE_ORIGIN . $final) {
        $faults[] = ['code' => 'canonical', 'text' => 'Canonical tag points at ' . ($page['canonical'] ?: 'nothing'), 'fix' => 'Point it at itself'];
    }
    if ($needs_schema !== '' && !in_array($needs_schema, $page['schema'], true)) {
        $faults[] = ['code' => 'schema', 'text' => "No $needs_schema structured data", 'fix' => $needs_schema === 'FAQPage' ? 'Add the FAQ block' : 'Add structured data'];
    }
    if (!in_array(GATE_ORIGIN . $final, $sitemap, true)) {
        $faults[] = ['code' => 'sitemap', 'text' => 'Missing from the XML sitemap', 'fix' => 'Add to sitemap'];
    }
    if ($final !== '/platform/' && !in_array($final, $linked, true)) {
        $faults[] = ['code' => 'orphan', 'text' => 'No other page links to it', 'fix' => 'Link it from the platform page'];
    }
    if ($page['hero']) {
        $what = implode(' and ', array_map(fn($h) => $h === 'lazy' ? 'loads late' : 'has no set size', $page['hero']));
        $faults[] = ['code' => 'hero', 'text' => "Main image $what, which slows the page and makes it jump", 'fix' => 'Load it first, at a fixed size'];
    }
    return $faults;
}
