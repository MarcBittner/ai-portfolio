<?php

namespace Gate;

final class Environments
{
    public const NAMES = ['dev', 'test', 'prod'];

    public function __construct(private string $dir)
    {
    }

    public static function parse(string $tfvars): array
    {
        preg_match_all('/^\s*(\w+)\s*=\s*("[^"]*"|[\w.]+)\s*$/m', $tfvars, $m, PREG_SET_ORDER);
        $out = [];
        foreach ($m as [, $key, $value]) {
            $out[$key] = trim($value, '"');
        }
        return $out;
    }

    /** $fixes: ["env.key" => value] applied on top of the files. */
    public function values(array $fixes = []): array
    {
        $out = [];
        foreach (self::NAMES as $env) {
            $out[$env] = self::parse(file_get_contents("$this->dir/envs/$env.tfvars"));
        }
        foreach ($fixes as $path => $value) {
            [$env, $key] = explode('.', $path, 2);
            $out[$env][$key] = $value;
        }
        return $out;
    }

    public function findings(array $fixes = []): array
    {
        $policy = json_decode(file_get_contents("$this->dir/policy.json"), true);
        $values = $this->values($fixes);
        $out = [];
        foreach ($policy['same_everywhere'] as $key) {
            foreach (['dev', 'test'] as $env) {
                $want = $values['prod'][$key] ?? '';
                $have = $values[$env][$key] ?? '';
                if ($have !== $want) {
                    $out[] = ['path' => "$env.$key", 'have' => $have, 'want' => $want,
                        'why' => "$env runs $key $have, production runs $want"];
                }
            }
        }
        foreach ($policy['prod_minimum'] as $key => $min) {
            $have = $values['prod'][$key] ?? '';
            $want = is_bool($min) ? var_export($min, true) : (string) $min;
            $ok = is_bool($min) ? $have === $want : (int) $have >= $min;
            if (!$ok) {
                $out[] = ['path' => "prod.$key", 'have' => $have, 'want' => $want,
                    'why' => "production $key is $have, the minimum is $want"];
            }
        }
        return $out;
    }
}
