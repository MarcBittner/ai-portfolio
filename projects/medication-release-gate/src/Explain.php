<?php

namespace Gate;

/** A model writes the on-call note; code checks it names every blocker and never clears the release. */
final class Explain
{
    private const SYSTEM = 'You write a note for the on-call engineer about a blocked release. '
        . 'Write one line for every blocker: its id, a colon, then one sentence saying what to do to fix it. '
        . 'Example: SEC-9: Upgrade the package to the fixed version and commit the lock file. '
        . 'Use only the blockers given. Never say the release is safe or may ship. Plain text only.';

    public static function problem(string $text, array $blockers): string
    {
        foreach ($blockers as $b) {
            if (!preg_match('/\b' . preg_quote($b['id'], '/') . '\b(.*)$/m', $text, $line)) {
                return "Draft rejected: it left out {$b['id']}";
            }
            if (str_word_count($line[1]) < 4) {
                return "Draft rejected: it gives no action for {$b['id']}";
            }
            if (str_contains($line[1], $b['text'])) {
                return "Draft rejected: it only repeats {$b['id']}";
            }
        }
        if (preg_match('/safe to (deploy|ship|release)|ready to (deploy|ship)|can (proceed|ship)/i', $text)) {
            return 'Draft rejected: it cleared a blocked release';
        }
        return '';
    }

    public static function note(string $version, array $blockers, ?callable $chat = null): array
    {
        $reason = 'Model unavailable';
        $chat ??= getenv('LLM_GATEWAY_URL') ? self::gateway(...) : null;
        $prompt = "Release $version is blocked by:\n" . self::list($blockers);
        // One retry that tells the model what the check rejected.
        for ($try = 0; $chat && $try < 2; $try++) {
            try {
                $text = $chat(self::SYSTEM, $try ? "$prompt\n\n$reason. Write the whole note again." : $prompt);
            } catch (\RuntimeException) {
                $reason = 'Model unavailable';
                break;
            }
            $reason = self::problem($text, $blockers);
            if (!$reason) {
                return ['text' => $text, 'source' => 'Language model',
                    'checked' => 'Checked by code: cites every blocker and does not clear the release'];
            }
        }
        return ['text' => "Release $version is blocked. Fix these before it ships:\n" . self::list($blockers),
            'source' => 'Fixed template (no model)', 'checked' => $reason];
    }

    private static function list(array $blockers): string
    {
        return implode("\n", array_map(fn ($b) => "{$b['id']}: {$b['text']}", $blockers));
    }

    private static function gateway(string $system, string $prompt): string
    {
        $context = stream_context_create(['http' => [
            'method' => 'POST', 'timeout' => 25,
            'header' => "content-type: application/json\r\nuser-agent: medication-release-gate\r\n",
            'content' => json_encode(['messages' => [['role' => 'system', 'content' => $system],
                ['role' => 'user', 'content' => $prompt]], 'max_tokens' => 600]),
        ]]);
        $raw = @file_get_contents(rtrim(getenv('LLM_GATEWAY_URL'), '/') . '/v1/chat/completions', false, $context);
        $data = json_decode((string) $raw, true);
        $text = trim($data['choices'][0]['message']['content'] ?? '');
        if ($text === '' || ($data['x_tier'] ?? '') === 'offline') {
            throw new \RuntimeException('no model available');
        }
        return $text;
    }
}
