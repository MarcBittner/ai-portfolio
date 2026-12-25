<?php

declare(strict_types=1);

namespace StockPush;

/** Every answer is worked out from the request alone. The server keeps nothing. */
final class Api
{
    private const LARGEST = 300_000;
    /** The page lists the latest cancelled orders of each rule and counts the rest. */
    private const EVENTS = 6;

    /** @return array{int,array<string,mixed>} */
    public static function answer(string $method, string $path, string $body): array
    {
        try {
            return match ("$method $path") {
                'GET /health' => [200, ['ok' => true]],
                'GET /api/sample' => [200, Sample::tables()],
                'POST /api/hour' => [200, self::hour(self::json($body))],
                'POST /api/many' => [200, self::many(self::json($body))],
                default => [404, ['detail' => 'There is no such address.']],
            };
        } catch (BadInput $e) {
            return [422, ['detail' => $e->getMessage()]];
        }
    }

    /** @return array<string,mixed> */
    private static function json(string $body): array
    {
        if (strlen($body) > self::LARGEST) {
            throw new BadInput('That is too much for one request. The limit is 300 KB.');
        }
        $raw = json_decode($body, true, 8);
        if (!is_array($raw)) {
            throw new BadInput('The request is not JSON.');
        }
        return $raw;
    }

    /**
     * @param array<string,mixed> $raw
     * @return array{Input,Settings}
     */
    private static function given(array $raw): array
    {
        $tables = Sample::tables();
        foreach (array_keys($tables) as $name) {
            if (isset($raw['tables'][$name])) {
                is_string($raw['tables'][$name]) || throw new BadInput("$name: needs text");
                $tables[$name] = $raw['tables'][$name];
            }
        }
        $in = Input::read(...$tables);
        $settings = $raw['settings'] ?? [];
        return [$in, Settings::read(is_array($settings) ? $settings : [], $in)];
    }

    /** @param array<string,mixed> $raw */
    private static function whole(array $raw, string $name, int $low, int $high): int
    {
        $v = $raw[$name] ?? $low;
        if (!is_int($v) || $v < $low || $v > $high) {
            throw new BadInput("$name: needs a whole number from $low to $high");
        }
        return $v;
    }

    /**
     * @param array<string,mixed> $raw
     * @return array<string,mixed>
     */
    private static function hour(array $raw): array
    {
        [$in, $settings] = self::given($raw);
        $minute = self::whole($raw, 'minute', 0, Hour::MINUTES);
        $got = (new Hour($in, $settings))->run(self::whole($raw, 'seed', 1, 1_000_000), $minute);
        $rules = array_map(static function (array $r): array {
            unset($r['known'], $r['stock'], $r['shown']);
            $r['events'] = array_slice($r['events'], -self::EVENTS);
            return $r;
        }, $got['rules']);
        $known = $got['rules']['planner']['known'];
        $channels = [];
        foreach ($in->channels as $name => $channel) {
            $order = $got['plan']['order'][$name];
            $go = $minute < Hour::MINUTES ? $got['plan']['now'][$name] : [];
            $channels[] = ['name' => (string) $name, ...$channel, 'away' => $got['away'][$name] ?? 0,
                'waiting' => count($order), 'go' => count($go),
                'next' => array_map(static fn (int $i): array => [
                    'product' => $in->listings[$i]['product'], 'shows' => $known[$i], ...$got['plan']['rows'][$i],
                ], array_slice($order, 0, max(3, count($go))))];
        }
        return ['minute' => $minute, 'rules' => $rules, 'channels' => $channels, 'listings' => array_map(
            static fn (array $l): array => ['channel' => $l['channel'], 'product' => $l['product']],
            $in->listings,
        ), 'outage' => $settings->outage, 'from' => $settings->from, 'to' => $settings->to];
    }

    /**
     * @param array<string,mixed> $raw
     * @return array<string,mixed>
     */
    private static function many(array $raw): array
    {
        [$in, $settings] = self::given($raw);
        return (new Hour($in, $settings))->many(100);
    }
}
