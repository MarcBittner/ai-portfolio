<?php
/** Loaded only in the throwaway run site: lets 240 requests come from one address with their made-up times. */
add_filter('lm_rate_limit', fn () => 1000000);
add_filter('lm_created_at', fn ($at) => $_SERVER['HTTP_X_RUN_AT'] ?? $at);
add_filter('lm_after_send', function ($hook) {
    $die = (int) getenv('LM_DIE_AFTER');
    if ($die <= 0) {
        return $hook;
    }
    $sent = 0;
    // The process ends after the stand-in saved the record and before the row was noted as sent.
    return function () use (&$sent, $die) {
        if (++$sent === $die) {
            exit(3);
        }
    };
});
