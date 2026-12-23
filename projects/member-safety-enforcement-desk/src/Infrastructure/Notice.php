<?php

declare(strict_types=1);

namespace Safety\Infrastructure;

use Safety\Domain\Policy;

/** Drafts the message to the member. A model may word it; code decides whether the wording can be shown. */
final class Notice
{
    private const OUTCOME = [
        'dismiss' => 'no action was taken on your account',
        'warn' => 'you have received a warning',
        'mute_24h' => 'your chat is muted for 24 hours',
        'restrict_messaging' => 'messaging is turned off on your account',
        'close_account' => 'your account has been closed',
    ];

    private const RULES = [
        'child_safety' => 'our rules for protecting young players',
        'harassment' => 'our rules against abusing other players',
        'spam' => 'our rules against spam and scams',
        'fair_play' => 'our fair play rules',
    ];

    public function __construct(private readonly string $gateway) {}

    /**
     * @param list<string> $otherHandles names that must never reach the member
     * @return array{text: string, source: string}
     */
    public function draft(string $action, string $category, array $otherHandles): array
    {
        $outcome = self::OUTCOME[$action] ?? self::OUTCOME['warn'];
        $template = sprintf('We reviewed activity on your account under %s, and %s. A person can look at this again: reply "appeal" within 30 days.', self::RULES[$category], $outcome);
        $text = $this->ask("Rewrite this notice to a game player in two or three calm, plain sentences. Keep the words \"$outcome\" and \"appeal\" exactly. Add no new facts. Notice: $template");
        if (null !== $text && $this->acceptable($text, $outcome, $otherHandles)) {
            return ['text' => $text, 'source' => 'Worded by a language model, then checked by code'];
        }

        return ['text' => $template, 'source' => null === $text ? 'Standard template (the model did not answer)' : 'Standard template (the model draft failed the checks)'];
    }

    /** @param list<string> $otherHandles */
    public function acceptable(string $text, string $outcome, array $otherHandles): bool
    {
        if (mb_strlen($text) > 600 || false === mb_stripos($text, $outcome) || false === mb_stripos($text, 'appeal')) {
            return false;
        }
        foreach ([...$otherHandles, 'reported you', 'report from', 'police'] as $banned) {
            if (false !== mb_stripos($text, $banned)) {
                return false;
            }
        }

        return true;
    }

    private function ask(string $prompt): ?string
    {
        if ('' === $this->gateway) {
            return null;
        }
        $body = json_encode(['messages' => [['role' => 'user', 'content' => $prompt]], 'max_tokens' => 160, 'temperature' => 0.2]);
        $context = stream_context_create(['http' => ['method' => 'POST', 'header' => "Content-Type: application/json\r\n", 'content' => $body, 'timeout' => 20]]);
        $raw = @file_get_contents(rtrim($this->gateway, '/').'/v1/chat/completions', false, $context);
        $text = json_decode((string) $raw, true)['choices'][0]['message']['content'] ?? null;

        return \is_string($text) ? trim($text, " \n\"") : null;
    }
}
