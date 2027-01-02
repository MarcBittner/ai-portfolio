<?php
/** Sends one week through the plugin's REST route, once for each rule, with faults on, and writes what happened. */

use LeadMatching\{Explain, PersonMatcher, Rest, Scorer};

[, $site, $weekFile, $out] = $argv;
$_SERVER['HTTP_HOST'] = '127.0.0.1:8098';
require $site . '/wp-load.php';
require __DIR__ . '/class-scorer.php';
require __DIR__ . '/class-explain.php';
require __DIR__ . '/fingerprint.php';

const WP_ROUTE = 'http://127.0.0.1:8098/index.php?rest_route=/lead-matching/v1/requests';
const STANDIN = 'http://127.0.0.1:8099/control';
const FAULTS = ['lose_answer' => 11, 'busy' => 13, 'limit' => 29];

function post(string $url, array $body, array $headers = []): array
{
    $c = curl_init($url);
    curl_setopt_array($c, [CURLOPT_POSTFIELDS => json_encode($body), CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 30,
        CURLOPT_HTTPHEADER => array_merge(['Content-Type: application/json'], $headers)]);
    $answer = curl_exec($c);
    return [(int) curl_getinfo($c, CURLINFO_RESPONSE_CODE), json_decode((string) $answer, true)];
}

function check(bool $ok, string $what): void
{
    if (!$ok) {
        fwrite(STDERR, "run failed: $what\n");
        exit(1);
    }
}

$week = json_decode(file_get_contents($weekFile), true, 512, JSON_THROW_ON_ERROR);
$requests = $week['requests'];
global $wpdb;
$table = lm_table();
$rules = [];

foreach (PersonMatcher::RULES as $rule) {
    $wpdb->query("DELETE FROM $table");
    $wpdb->query("DELETE FROM {$table}_lock");
    update_option('lm_rule', $rule);
    post(STANDIN, ['reset' => true]);
    post(STANDIN, ['faults' => FAULTS]);

    $repeats = 0;
    foreach ($requests as $i => $r) {
        $body = ['form_token' => Rest::token(time() - 10)] + array_diff_key($r, ['at' => 1, 'truth' => 1]);
        [$status] = post(WP_ROUTE, $body, ["X-Run-At: {$r['at']}"]);
        check($status === 201, "request $i answered $status");
        if ($i % 20 === 7) {
            // The button pressed again with the same id.
            [$status] = post(WP_ROUTE, $body, ["X-Run-At: {$r['at']}"]);
            check($status === 200, "repeat $i answered $status");
            $repeats++;
        }
    }
    $other = ['form_token' => Rest::token(time() - 10), 'first_name' => 'Someone else'];
    [$conflict] = post(WP_ROUTE, $other + array_diff_key($requests[0], ['at' => 1, 'truth' => 1]));
    check($conflict === 409, "same id with other content answered $conflict");

    // One worker dies after a send; then two workers run side by side.
    $worker = [PHP_BINARY, __DIR__ . '/worker.php', $site];
    $dying = proc_open($worker, [1 => STDOUT, 2 => STDERR], $pipes, null, ['LM_DIE_AFTER' => '25'] + getenv());
    $died = proc_close($dying) === 3;
    check($died, 'the first worker should have died');
    $wpdb->query("UPDATE $table SET locked_until = 0 WHERE status = 'sending'");
    $wpdb->query("UPDATE {$table}_lock SET locked_until = 0");
    $pair = [proc_open($worker, [1 => STDOUT, 2 => STDERR], $p1), proc_open($worker, [1 => STDOUT, 2 => STDERR], $p2)];
    foreach ($pair as $process) {
        check(proc_close($process) === 0, 'a worker failed');
    }

    $rows = $wpdb->get_results("SELECT * FROM $table ORDER BY id", ARRAY_A);
    check(count($rows) === count($requests), 'the table holds ' . count($rows));
    [, $list] = post(STANDIN, []);
    $ids = array_column($list['requests'], 'Submission_Id__c');
    check(count($ids) === count($requests) && count(array_unique($ids)) === count($ids), 'customer list holds ' . count($ids) . ' requests');
    check(count(array_filter($rows, fn ($r) => $r['status'] === 'sent')) === count($requests), 'not every row was sent');

    $decisions = [];
    foreach ($rows as $i => $row) {
        check($row['submission_id'] === $requests[$i]['submission_id'], "row $i is out of order");
        $decisions[] = ['entry' => $row['entry_key'], 'verdict' => $row['verdict'], 'why' => $row['why'],
            'maybe' => $row['maybe_keys'] === '' ? [] : explode(',', $row['maybe_keys'])];
    }
    $score = Scorer::score($rule, $requests, $decisions);

    // The scorer must agree with what the customer list really says.
    $leads = array_column($list['leads'], null, 'Entry_Id__c');
    $byEntry = [];
    foreach ($decisions as $i => $d) {
        $byEntry[$d['entry']][] = $i;
    }
    check(count($leads) === count($byEntry), 'entries: ' . count($leads) . ' in the list, ' . count($byEntry) . ' in the table');
    foreach ($byEntry as $key => $members) {
        $shown = $requests[$rule === 'name' ? $members[0] : end($members)];
        check($leads[$key]['FirstName'] === $shown['first_name'], "entry $key bears another name");
    }

    $rules[$rule] = array_intersect_key($score, array_flip(['people', 'one', 'none', 'two', 'colleague'])) + [
        'none_list' => array_values(array_map(fn ($p) => Explain::none($requests[$p[0]], $requests[$p[1]]), $score['none_list'])),
        'two_list' => array_values(array_map(fn ($p) => Explain::two($rule, $requests[$p[0]], $requests[$p[1]]), $score['two_list'])),
        'colleague_list' => array_map(fn ($p) => Explain::colleague($requests[$p[0]], $requests[$p[1]], $p[2]), $score['colleague_list']),
        'wrong' => array_keys($score['none_list'] + $score['two_list']),
        'delivery' => ['presses' => count($requests) + $repeats, 'stored' => count($rows), 'in_list' => count($ids), 'entries' => count($leads),
            'answers_lost' => $list['faulted']['lose_answer'] ?? 0, 'busy' => $list['faulted']['busy'] ?? 0,
            'over_limit' => $list['faulted']['limit'] ?? 0, 'worker_died' => 1, 'changed_content_refused' => 1],
    ];
    fwrite(STDOUT, "$rule: {$score['people']} people, {$score['one']} one, {$score['none']} none, {$score['two']} two, {$score['colleague']} colleague\n");
}

// Where another rule does better than the name rule, the page says so.
$better = [];
foreach ($rules['name']['wrong'] as $person) {
    $by = array_values(array_filter(['email', 'phone', 'either'], fn ($r) => !in_array($person, $rules[$r]['wrong'], true)));
    $i = array_key_first(array_filter($requests, fn ($r) => $r['truth']['person'] === $person));
    if ($by) {
        $better[] = ['name' => "{$requests[$i]['first_name']} {$requests[$i]['last_name']}", 'rules' => $by];
    }
}
foreach ($rules as &$r) {
    unset($r['wrong']);
}
unset($r);

global $wp_version;
file_put_contents($out, json_encode([
    'run_date' => gmdate('Y-m-d'), 'wordpress' => $wp_version, 'php' => PHP_VERSION,
    'fingerprint' => fingerprint(dirname(__DIR__) . '/plugin/lead-matching'),
    'requests' => count($requests), 'seed' => $week['seed'], 'mix' => $week['mix'], 'rules' => $rules, 'better_elsewhere' => $better,
], JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR) . "\n");
