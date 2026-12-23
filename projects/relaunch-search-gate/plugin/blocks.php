<?php
// Two Gutenberg blocks marketing can drop on any page, rendered on the server.

defined('ABSPATH') || exit;

const GATE_FAQ = [
    'Which clouds does it manage?' => 'Private clouds and the major public clouds, from one catalogue.',
    'Does right-sizing restart my workloads?' => 'Changes follow your rollout rules, so restarts happen only where you allow them.',
    'How long does a trial take to set up?' => 'Most teams see their first recommendations within a day.',
];

add_action('init', function () {
    wp_register_script('search-gate-blocks', plugins_url('blocks/editor.js', __FILE__), ['wp-blocks', 'wp-element', 'wp-server-side-render'], '1.0.0', true);
    register_block_type('search-gate/faq', ['api_version' => 3, 'title' => 'FAQ with structured data', 'category' => 'widgets', 'editor_script_handles' => ['search-gate-blocks'], 'render_callback' => 'gate_render_faq']);
    register_block_type('search-gate/savings', ['api_version' => 3, 'title' => 'Savings calculator', 'category' => 'widgets', 'editor_script_handles' => ['search-gate-blocks'], 'render_callback' => 'gate_render_savings']);
});

function gate_render_faq(): string
{
    $html = '<section class="faq">';
    $items = [];
    foreach (GATE_FAQ as $q => $a) {
        $html .= '<h3>' . esc_html($q) . '</h3><p>' . esc_html($a) . '</p>';
        $items[] = ['@type' => 'Question', 'name' => $q, 'acceptedAnswer' => ['@type' => 'Answer', 'text' => $a]];
    }
    $data = ['@context' => 'https://schema.org', '@type' => 'FAQPage', 'mainEntity' => $items];
    return $html . '</section><script type="application/ld+json">' . wp_json_encode($data, JSON_HEX_TAG) . '</script>';
}

function gate_render_savings(): string
{
    return '<form class="savings" onsubmit="return false"><label>Monthly Kubernetes bill (USD)<input type="number" min="0" step="1000" value="40000"></label>'
        . '<label>CPU requested but never used (%)<input type="number" min="0" max="90" value="35"></label>'
        . '<p>Estimated monthly saving: <output>$9,800</output> <small>assumes 70% of unused requests can be removed</small></p></form>'
        . "<script>(()=>{const f=document.currentScript.previousElementSibling,[b,w]=f.querySelectorAll('input');f.addEventListener('input',()=>{f.querySelector('output').textContent='$'+Math.round(Math.max(0,b.value)*Math.min(90,Math.max(0,w.value))/100*0.7).toLocaleString('en-US')})})()</script>";
}
