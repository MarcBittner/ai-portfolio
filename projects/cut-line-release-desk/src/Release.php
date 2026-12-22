<?php

declare(strict_types=1);

namespace Desk;

use Desk\Waf\FixedAllowlist;
use Desk\Waf\ProposedAllowlist;

/** Release go/no-go: every answer comes from running the code or from a field a person filled in. */
final class Release
{
    private const ALLOWED = ['203.0.113.1', '198.51.100.0/24', ''];
    private const CASES = [
        ['A listed monitor gets through', '203.0.113.1', true],
        ['A neighbouring address stays blocked', '203.0.113.19', false],
        ['An address inside a listed range gets through', '198.51.100.7', true],
        ['A stranger stays blocked (the list has one blank line)', '192.0.2.50', false],
    ];
    private const CLASSES = ['proposed' => ProposedAllowlist::class, 'fixed' => FixedAllowlist::class];

    /** @return list<array{name:string,ip:string,expected:bool,got:bool,pass:bool}> */
    public static function checks(string $version): array
    {
        $class = self::CLASSES[$version];

        return array_map(function (array $c) use ($class) {
            [$name, $ip, $expected] = $c;
            $got = $class::allows($ip, self::ALLOWED);

            return ['name' => $name, 'ip' => $ip, 'expected' => $expected, 'got' => $got, 'pass' => $got === $expected];
        }, self::CASES);
    }

    /**
     * @param array{version:string,checked_version:?string,rollback:string,oncall:string} $state
     * @return array<string,mixed>
     */
    public static function view(array $state): array
    {
        $checked = $state['checked_version'] === $state['version'];
        $checks = $checked ? self::checks($state['version']) : [];
        $failed = count(array_filter($checks, fn (array $c) => !$c['pass']));
        $blockers = [];
        if (!$checked) {
            $blockers[] = 'The checks have not been run on this version.';
        } elseif ($failed) {
            $blockers[] = "{$failed} of " . count($checks) . ' checks fail.';
        }
        if (trim($state['rollback']) === '') {
            $blockers[] = 'No rollback step is written.';
        }
        if (trim($state['oncall']) === '') {
            $blockers[] = 'Nobody is named on call for it.';
        }
        $source = (string) (new \ReflectionClass(self::CLASSES[$state['version']]))->getFileName();
        $code = (string) file_get_contents($source);

        return [
            'version' => $state['version'],
            'allowed' => self::ALLOWED,
            'code' => rtrim(substr($code, (int) strpos($code, 'final class'))),
            'checks' => $checks,
            'blockers' => $blockers,
            'rollback' => $state['rollback'],
            'oncall' => $state['oncall'],
        ];
    }
}
