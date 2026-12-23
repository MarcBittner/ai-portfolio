<?php

namespace Gate;

final class Gate
{
    public function __construct(private string $root)
    {
    }

    public function candidates(): array
    {
        return ['4.2.0', '4.2.1'];
    }

    public static function orders(int $count = 336): array
    {
        $out = [];
        for ($i = 0; $i < $count; $i++) {
            $out[] = ['id' => 'MO-' . (1000 + $i), 'hour' => $i % 24, 'weekend' => intdiv($i, 24) % 7 >= 5,
                'urgent' => intdiv($i, 24) % 2 === 0];
        }
        return $out;
    }

    public function rules(string $version): callable
    {
        return require "$this->root/releases/$version/OrderRules.php";
    }

    /** Runs the same orders through the live rules and the candidate and lists every order that gets worse. */
    public function canary(string $candidate, string $live = 'current'): array
    {
        $was = $this->rules($live);
        $now = $this->rules($candidate);
        $orders = self::orders();
        $late = [];
        foreach ($orders as $order) {
            $a = $was($order);
            $b = $now($order);
            if ($a !== $b) {
                $late[] = $order + ['was' => $a, 'now' => $b];
            }
        }
        return ['replayed' => count($orders), 'changed' => count($late), 'examples' => array_slice($late, 0, 5)];
    }

    public function security(string $version): array
    {
        $dir = "$this->root/releases/$version";
        $out = [];
        $advisories = json_decode(file_get_contents("$this->root/security/advisories.json"), true);
        $lock = json_decode(file_get_contents("$dir/composer.lock"), true);
        foreach ($lock['packages'] as $package) {
            foreach ($advisories as $a) {
                if ($a['package'] === $package['name'] && version_compare($package['version'], $a['fixed_in'], '<')) {
                    $out[] = "composer.lock: {$package['name']} {$package['version']} is vulnerable, fixed in {$a['fixed_in']}";
                }
            }
        }
        $docker = file_get_contents("$dir/Dockerfile");
        if (preg_match('/^FROM\s+\S+:latest\b/m', $docker)) {
            $out[] = 'Dockerfile: base image uses the "latest" tag, pin a version such as php:8.3-fpm-alpine';
        }
        if (!preg_match('/^USER\s+(?!root\b|0\b)\S+/m', $docker)) {
            $out[] = 'Dockerfile: the container runs as root, add a USER line';
        }
        foreach (file("$dir/env.example", FILE_IGNORE_NEW_LINES) as $line) {
            if (preg_match('/^(\w*(?:PASSWORD|SECRET|TOKEN|KEY)\w*)=(?!\$\{)(.+)$/', $line, $m)) {
                $out[] = "env.example: {$m[1]} holds a literal value";
            }
        }
        return $out;
    }

    /** Every reason this candidate may not reach production, each with a short id. */
    public function check(string $version, array $envFindings): array
    {
        if (!in_array($version, $this->candidates(), true)) {
            throw new \InvalidArgumentException("unknown release $version");
        }
        $security = $this->security($version);
        $canary = $this->canary($version);
        $blockers = [];
        if ($canary['changed']) {
            $first = $canary['examples'][0];
            $blockers[] = ['id' => 'CAN-1', 'text' => sprintf(
                'the new routing rules change %d of %d replayed orders; %s waits %d h today and %d h with this release',
                $canary['changed'],
                $canary['replayed'],
                $first['id'],
                $first['was']['hours'],
                $first['now']['hours']
            )];
        }
        foreach ($envFindings as $i => $f) {
            $blockers[] = ['id' => 'ENV-' . ($i + 1), 'text' => $f['why']];
        }
        foreach ($security as $i => $text) {
            $blockers[] = ['id' => 'SEC-' . ($i + 1), 'text' => $text];
        }
        return ['version' => $version, 'passed' => !$blockers, 'blockers' => $blockers,
            'security' => $security, 'canary' => $canary];
    }
}
