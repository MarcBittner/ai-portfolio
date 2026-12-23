<?php
add_action('wp_enqueue_scripts', fn() => wp_enqueue_style('helmstack', get_stylesheet_uri(), [], '1.0.0'));

add_action('wp_head', function () {
    $page = $GLOBALS['gate_page'] ?? null;
    if (!$page) {
        echo '<meta name="robots" content="noindex">';
        return;
    }
    $path = get_post_meta($page->ID, 'gate_path', true);
    $canonical = get_post_meta($page->ID, 'gate_canonical', true) ?: GATE_ORIGIN . $path;
    echo '<link rel="canonical" href="' . esc_url($canonical) . '">' . "\n";
    if (get_post_meta($page->ID, 'gate_noindex', true)) {
        echo '<meta name="robots" content="noindex, nofollow">' . "\n";
    }
    $type = get_post_meta($page->ID, 'gate_schema', true);
    if ($type) {
        $data = ['@context' => 'https://schema.org', '@type' => $type, 'name' => $page->post_title, 'url' => GATE_ORIGIN . $path, 'publisher' => ['@type' => 'Organization', 'name' => 'Helmstack', 'url' => GATE_ORIGIN]];
        echo '<script type="application/ld+json">' . wp_json_encode($data, JSON_HEX_TAG) . '</script>' . "\n";
    }
});
