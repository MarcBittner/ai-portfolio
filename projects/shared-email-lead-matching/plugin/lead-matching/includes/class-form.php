<?php

namespace LeadMatching;

/** The [lead_request_form] shortcode. */
final class Form
{
    private const FIELDS = [
        'first_name' => ['Your first name', 'text', 'given-name', true, ''],
        'last_name' => ['Your last name', 'text', 'family-name', true, ''],
        'email' => ['Email', 'email', 'email', true, ''],
        'phone' => ['Phone number', 'tel', 'tel', true, 'Type it any way you like, with area code.'],
        'street' => ['Street address', 'text', 'street-address', false, 'You may leave this empty.'],
        'wearer' => ['Who will wear the watch?', 'text', 'off', false, 'Leave empty if it is you.'],
    ];

    public static function render(): string
    {
        $base = plugins_url('assets/', dirname(__DIR__) . '/lead-matching.php');
        wp_enqueue_style('lm-form', $base . 'form.css', [], '1.0.0');
        wp_enqueue_script('lm-form', $base . 'form.js', [], '1.0.0', true);

        $html = '<form class="lm-form" novalidate data-endpoint="' . esc_url(rest_url('lead-matching/v1/requests')) . '">';
        $html .= '<noscript><p>This form needs JavaScript. Please phone us instead.</p></noscript>';
        foreach (self::FIELDS as $name => [$label, $type, $auto, $required, $hint]) {
            $id = 'lm-' . $name;
            $html .= '<p class="lm-field"><label for="' . esc_attr($id) . '">' . esc_html($label) . '</label>';
            if ($hint !== '') {
                $html .= '<span class="lm-hint" id="' . esc_attr($id) . '-hint">' . esc_html($hint) . '</span>';
            }
            $html .= '<input id="' . esc_attr($id) . '" name="' . esc_attr($name) . '" type="' . esc_attr($type) . '" autocomplete="' . esc_attr($auto) . '"'
                . ($required ? ' required' : '') . ' aria-describedby="' . esc_attr($id) . '-error' . ($hint !== '' ? ' ' . esc_attr($id) . '-hint' : '') . '">';
            $html .= '<span class="lm-error" id="' . esc_attr($id) . '-error"></span></p>';
        }
        $html .= '<p class="lm-trap" aria-hidden="true"><label>Leave this empty<input name="company_website" tabindex="-1" autocomplete="off"></label></p>';
        $html .= '<input type="hidden" name="form_token" value="' . esc_attr(Rest::token(time())) . '">';
        $html .= '<p><button type="submit">Ask for a call</button></p>';
        $html .= '<p class="lm-status" role="status" tabindex="-1"></p></form>';
        return $html;
    }
}
