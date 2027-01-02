<?php

namespace LeadMatching;

/** The rule setting, and the list a colleague works through. */
final class Admin
{
    public const LABELS = [
        'email' => 'the email is the same',
        'phone' => 'the phone number is the same',
        'either' => 'the email or the phone is the same',
        'name' => 'the name fits, and the email or the phone is the same; unclear ones go to a colleague',
    ];

    public static function settings(): void
    {
        register_setting('lm', 'lm_rule', [
            'type' => 'string', 'default' => 'name',
            'sanitize_callback' => fn ($v) => in_array($v, PersonMatcher::RULES, true) ? $v : 'name',
        ]);
    }

    public static function menu(): void
    {
        add_options_page('Lead requests', 'Lead requests', 'manage_options', 'lead-matching', [self::class, 'page']);
    }

    public static function page(): void
    {
        if (!current_user_can('manage_options')) {
            return;
        }
        echo '<div class="wrap"><h1>Lead requests</h1><form method="post" action="options.php">';
        settings_fields('lm');
        echo '<p><label for="lm_rule">Count two requests as one person when </label><select id="lm_rule" name="lm_rule">';
        foreach (self::LABELS as $value => $label) {
            echo '<option value="' . esc_attr($value) . '"' . selected(lm_rule(), $value, false) . '>' . esc_html($label) . '</option>';
        }
        echo '</select></p><p>A new rule applies to requests that have not been sorted yet.</p>';
        submit_button();
        echo '</form><h2>For a colleague</h2><table class="widefat"><thead><tr><th>Name</th><th>Phone</th><th>Why</th></tr></thead><tbody>';
        foreach (lm_store()->all() as $row) {
            if ($row['verdict'] !== 'unclear' && $row['status'] !== 'refused') {
                continue;
            }
            $why = $row['status'] === 'refused' ? "Not accepted: {$row['last_error']}, field {$row['refused_field']}" : "Maybe the same person. {$row['why']}";
            echo '<tr><td>' . esc_html($row['first_name'] . ' ' . $row['last_name']) . '</td><td>' . esc_html($row['phone']) . '</td><td>' . esc_html($why) . '</td></tr>';
        }
        echo '</tbody></table></div>';
    }
}
