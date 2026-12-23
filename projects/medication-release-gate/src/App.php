<?php

namespace Gate;

final class App
{
    private Environments $environments;
    private Gate $gate;

    public function __construct(private string $root, private string $stateFile)
    {
        $this->environments = new Environments("$root/infra");
        $this->gate = new Gate($root);
    }

    /** @return array{0:int,1:array|string} HTTP status and body. */
    public function handle(string $method, string $path, array $input): array
    {
        if ($method === 'GET' && $path === '/health') {
            return [200, ['ok' => true]];
        }
        $lock = fopen("$this->stateFile.lock", 'c');
        flock($lock, LOCK_EX);
        try {
            $state = is_file($this->stateFile) ? json_decode(file_get_contents($this->stateFile), true) : null;
            $state ??= ['fixes' => [], 'live' => '4.1.0', 'previous' => null, 'log' => []];
            if ($method === 'GET' && $path === '/metrics') {
                return [200, $this->metrics($state)];
            }
            [$status, $body] = $this->route($method, $path, $input, $state);
            file_put_contents($this->stateFile, json_encode($state));
            return [$status, $body];
        } finally {
            flock($lock, LOCK_UN);
        }
    }

    private function route(string $method, string $path, array $input, array &$state): array
    {
        $version = (string) ($input['version'] ?? '');
        $known = in_array($version, $this->gate->candidates(), true);
        switch ("$method $path") {
            case 'GET /api/state':
                return [200, $this->view($state)];
            case 'POST /api/reset':
                $state = ['fixes' => [], 'live' => '4.1.0', 'previous' => null, 'log' => []];
                return [200, $this->view($state)];
            case 'POST /api/fix':
                foreach ($this->environments->findings($state['fixes']) as $f) {
                    if ($f['path'] === ($input['path'] ?? '')) {
                        $state['fixes'][$f['path']] = $f['want'];
                        $this->log($state, 'info', "environment fixed: {$f['path']} = {$f['want']}");
                        return [200, $this->view($state)];
                    }
                }
                return [404, ['error' => 'No such finding']];
            case 'POST /api/gate':
            case 'POST /api/deploy':
            case 'POST /api/explain':
                if (!$known) {
                    return [422, ['error' => 'Unknown release']];
                }
                $result = $this->gate->check($version, $this->environments->findings($state['fixes']));
                if ($path === '/api/explain') {
                    return $result['passed']
                        ? [409, ['error' => 'Nothing blocks this release']]
                        : [200, Explain::note($version, $result['blockers'])];
                }
                if (!$result['passed']) {
                    $this->log($state, 'alert', "release $version blocked: " . implode(' ', array_column($result['blockers'], 'id')));
                    return [$path === '/api/deploy' ? 409 : 200, $result + ['error' => 'The gate blocks this release']];
                }
                if ($path === '/api/deploy') {
                    if ($state['live'] === $version) {
                        return [409, ['error' => "$version is already live"]];
                    }
                    [$state['previous'], $state['live']] = [$state['live'], $version];
                    $this->log($state, 'info', "release $version deployed to production");
                } else {
                    $this->log($state, 'info', "release $version passed the gate");
                }
                return [200, $result];
            case 'POST /api/rollback':
                if (!$state['previous']) {
                    return [409, ['error' => 'Nothing to roll back']];
                }
                $this->log($state, 'alert', "rolled back {$state['live']} to {$state['previous']}");
                [$state['live'], $state['previous']] = [$state['previous'], null];
                return [200, $this->view($state)];
            case 'POST /api/drill':
                $drill = Drill::run((bool) ($input['journaling'] ?? true));
                $this->log($state, $drill['passed'] ? 'info' : 'alert', $drill['passed']
                    ? "restore drill passed: 0 orders lost in {$drill['restore_ms']} ms"
                    : "restore drill failed: {$drill['lost']} orders lost, page on-call");
                return [200, $drill];
            default:
                return [404, ['error' => 'Not found']];
        }
    }

    private function view(array $state): array
    {
        return ['environments' => $this->environments->values($state['fixes']),
            'findings' => $this->environments->findings($state['fixes']),
            'candidates' => $this->gate->candidates(), 'live' => $state['live'],
            'previous' => $state['previous'], 'log' => $state['log']];
    }

    private function log(array &$state, string $level, string $message): void
    {
        $entry = ['at' => gmdate('H:i:s'), 'level' => $level, 'message' => $message];
        $state['log'] = array_slice([$entry, ...$state['log']], 0, 12);
        error_log(json_encode($entry));
    }

    private function metrics(array $state): string
    {
        $alerts = count(array_filter($state['log'], fn ($e) => $e['level'] === 'alert'));
        return "environment_findings " . count($this->environments->findings($state['fixes'])) . "\n"
            . "recent_alerts $alerts\n";
    }
}
