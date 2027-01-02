<?php

namespace LeadMatching;

/**
 * POST /wp-json/lead-matching/v1/requests. Public, because anyone may ask for a call; so it checks for
 * robots and limits each address. It answers "Thank you" only after the row is stored.
 */
final class Rest
{
    private const MIN_SECONDS = 3;

    public static function register(): void
    {
        register_rest_route('lead-matching/v1', '/requests', [
            'methods' => 'POST',
            'permission_callback' => '__return_true',
            'callback' => [self::class, 'create'],
            'args' => self::args(),
        ]);
    }

    public static function args(): array
    {
        $text = fn (int $max, bool $required = false) => [
            'type' => 'string', 'required' => $required, 'default' => '',
            'sanitize_callback' => 'sanitize_text_field',
            'validate_callback' => function ($v) use ($max, $required) {
                if (!is_string($v) || mb_strlen($v) > $max) {
                    return new \WP_Error('too_long', "Please use at most $max characters.");
                }
                return !$required || trim($v) !== '' ? true : new \WP_Error('empty', 'Please fill this in.');
            },
        ];
        return [
            'submission_id' => ['type' => 'string', 'required' => true,
                'validate_callback' => fn ($v) => is_string($v) && PressIdentity::valid($v),
                'sanitize_callback' => 'sanitize_text_field'],
            'first_name' => $text(100, true),
            'last_name' => $text(100, true),
            'email' => ['type' => 'string', 'required' => true,
                'sanitize_callback' => fn ($v) => sanitize_email(trim($v)),
                'validate_callback' => fn ($v) => is_string($v) && is_email(trim($v))
                    ? true : new \WP_Error('email', 'Please check the email address, for example name@example.com.')],
            'phone' => ['type' => 'string', 'required' => true,
                'sanitize_callback' => 'sanitize_text_field',
                // Taken as typed: brackets, dashes, dots and spaces are all fine.
                'validate_callback' => fn ($v) => is_string($v) && mb_strlen($v) <= 40 && preg_match('/^[\d\s().+-]+$/', trim($v))
                    && strlen(Normalizer::phone($v)) === 10
                    ? true : new \WP_Error('phone', 'Please give a phone number with area code, 10 digits.')],
            'street' => $text(200),
            'wearer' => $text(100),
            'utm_source' => $text(100),
            'utm_medium' => $text(100),
            'utm_campaign' => $text(100),
            'form_token' => $text(100, true),
            'company_website' => $text(200),
        ];
    }

    public static function token(int $openedAt): string
    {
        return $openedAt . '.' . hash_hmac('sha256', 'lm-form|' . $openedAt, wp_salt('nonce'));
    }

    private static function looksLikeARobot(\WP_REST_Request $request): bool
    {
        [$opened] = explode('.', $request['form_token'] . '.');
        $age = time() - (int) $opened;
        return $request['company_website'] !== '' || !hash_equals(self::token((int) $opened), $request['form_token'])
            || $age < self::MIN_SECONDS || $age > DAY_IN_SECONDS;
    }

    private static function overTheLimit(): bool
    {
        $key = 'lm_rate_' . substr(wp_hash($_SERVER['REMOTE_ADDR'] ?? ''), 0, 20);
        $count = (int) get_transient($key) + 1;
        set_transient($key, $count, 10 * MINUTE_IN_SECONDS);
        return $count > (int) apply_filters('lm_rate_limit', 10);
    }

    public static function create(\WP_REST_Request $request): \WP_REST_Response|\WP_Error
    {
        if (self::looksLikeARobot($request)) {
            return new \WP_Error('robot', 'Please wait a moment and press the button again.', ['status' => 400]);
        }
        if (self::overTheLimit()) {
            return new \WP_Error('limit', 'Too many requests from here. Please try again in ten minutes.', ['status' => 429]);
        }
        $fields = [];
        foreach (PressIdentity::FIELDS as $name) {
            $fields[$name] = (string) $request[$name];
        }
        $outcome = lm_store()->add($request['submission_id'], $fields, apply_filters('lm_created_at', null, $request));
        if ($outcome === 'conflict') {
            return new \WP_Error('conflict', 'This form was already sent with other details. Please reload the page.', ['status' => 409]);
        }
        if ($outcome === 'new') {
            wp_schedule_single_event(time(), 'lm_send');
        }
        return new \WP_REST_Response(['message' => 'Thank you. We will call you.', 'outcome' => $outcome], $outcome === 'new' ? 201 : 200);
    }
}
