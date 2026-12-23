<?php

declare(strict_types=1);

namespace Review\Domain\Rule;

use Review\Domain\Change;
use Review\Domain\ChangedFile;
use Review\Domain\Finding;
use Review\Domain\Severity;

/** A client model marked `@reads <Response>` must only declare fields the PHP `<Response>` class sends. */
final class ClientContract implements Rule
{
    private const FIELD = [
        'web' => '/^\s*(\w+)\??\s*:/m',
        'ios' => '/^\s*(?:let|var)\s+(\w+)\s*:/m',
        'android' => '/\bval\s+(\w+)\s*:/',
    ];
    private const NAMES = ['web' => 'The website', 'ios' => 'The iPhone app', 'android' => 'The Android app'];

    public function name(): string
    {
        return 'Web, iPhone and Android agree with the server';
    }

    public function check(Change $change): array
    {
        $sent = [];
        foreach ($change->inLayer('backend') as $file) {
            if (preg_match('/class\s+(\w+Response)\b/', $file->content, $m)) {
                $sent[$m[1]] = (new PhpSource($file->content))->arrayKeys();
            }
        }

        $found = [];
        foreach ($change->inLayer('web', 'ios', 'android') as $file) {
            $missing = $this->missing($file, $sent);
            if ($missing) {
                $found[] = new Finding(
                    $this->name(), 'Release', Severity::Blocker,
                    self::NAMES[$file->layer()].' still reads '.implode(', ', $missing).', which the server no longer sends',
                    'Phones keep the old app for weeks, so the screen breaks for children who have not updated.',
                    'When a response field changes, keep the old name until web, iPhone and Android have all shipped the new one.',
                    $file->path, $file->lineOf($missing[0]),
                );
            }
        }

        return $found;
    }

    /**
     * @param array<string, array<string, int>> $sent
     *
     * @return list<string>
     */
    private function missing(ChangedFile $file, array $sent): array
    {
        if (!preg_match('/@reads\s+(\w+)/', $file->content, $m) || !isset($sent[$m[1]])) {
            return [];
        }
        preg_match_all(self::FIELD[$file->layer()], $file->content, $fields);

        return array_values(array_diff($fields[1], array_keys($sent[$m[1]])));
    }
}
