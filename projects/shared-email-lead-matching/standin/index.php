<?php
/**
 * A small stand-in for Salesforce: update-or-create by External ID (201 made, 200 changed, 300 several match),
 * field lengths and faults. It follows the public REST shape as far as known and is not Salesforce.
 * Run: php -S 127.0.0.1:8099 standin/index.php
 */

const LIMITS = ['FirstName' => 40, 'LastName' => 80, 'Email' => 80, 'Phone' => 40, 'Street' => 255];

$db = new PDO('sqlite:' . (getenv('STANDIN_DB') ?: sys_get_temp_dir() . '/standin.sqlite'));
$db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
$db->setAttribute(PDO::ATTR_TIMEOUT, 10);
$db->exec('CREATE TABLE IF NOT EXISTS records (n INTEGER PRIMARY KEY, object TEXT, extid TEXT, data TEXT)');
$db->exec('CREATE TABLE IF NOT EXISTS state (k TEXT PRIMARY KEY, v TEXT)');

function state(PDO $db, string $k, $default)
{
    $s = $db->prepare('SELECT v FROM state WHERE k = ?');
    $s->execute([$k]);
    $v = $s->fetchColumn();
    return $v === false ? $default : json_decode($v, true);
}

function keep(PDO $db, string $k, $v): void
{
    $db->prepare('INSERT OR REPLACE INTO state (k, v) VALUES (?, ?)')->execute([$k, json_encode($v)]);
}

function answer(int $status, $body): void
{
    http_response_code($status);
    header('Content-Type: application/json');
    echo json_encode($body);
    exit;
}

$path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
$input = json_decode(file_get_contents('php://input'), true) ?? [];

if ($path === '/control') {
    if (!empty($input['reset'])) {
        $db->exec('DELETE FROM records; DELETE FROM state');
    }
    if (isset($input['faults'])) {
        keep($db, 'faults', $input['faults']);
    }
    if (!empty($input['seed_twins'])) {
        foreach ([1, 2] as $i) {
            $db->prepare('INSERT INTO records (object, extid, data) VALUES (?, ?, ?)')->execute(['Lead', $input['seed_twins'], '{}']);
        }
    }
    $out = ['leads' => [], 'requests' => [], 'faulted' => state($db, 'faulted', (object) []), 'calls' => state($db, 'calls', 0)];
    foreach ($db->query('SELECT * FROM records ORDER BY n') as $r) {
        $name = $r['object'] === 'Lead' ? 'leads' : 'requests';
        $key = $r['object'] === 'Lead' ? 'Entry_Id__c' : 'Submission_Id__c';
        $out[$name][] = [$key => $r['extid']] + json_decode($r['data'], true);
    }
    answer(200, $out);
}

if ($_SERVER['REQUEST_METHOD'] !== 'PATCH' || !preg_match('#^/services/data/v61\.0/sobjects/(Lead|Form_Request__c)/[A-Za-z_]+/([^/]+)$#', $path, $m)) {
    answer(404, [['errorCode' => 'NOT_FOUND', 'message' => 'no such resource']]);
}
[, $object, $extid] = $m;
$extid = rawurldecode($extid);

$db->exec('BEGIN IMMEDIATE');
$calls = state($db, 'calls', 0) + 1;
keep($db, 'calls', $calls);
$fault = '';
foreach (state($db, 'faults', []) as $name => $every) {
    if ($every > 0 && $calls % $every === 0) {
        $fault = $name;
        break;
    }
}
if ($fault !== '') {
    $faulted = state($db, 'faulted', []);
    $faulted[$fault] = ($faulted[$fault] ?? 0) + 1;
    keep($db, 'faulted', $faulted);
}
if ($fault === 'busy' || $fault === 'limit') {
    $db->exec('COMMIT');
    $fault === 'busy' ? answer(503, [['errorCode' => 'SERVER_UNAVAILABLE', 'message' => 'busy']])
        : answer(403, [['errorCode' => 'REQUEST_LIMIT_EXCEEDED', 'message' => 'TotalRequests Limit exceeded.']]);
}

$refuse = null;
foreach (LIMITS as $field => $max) {
    if ($object === 'Lead' && mb_strlen((string) ($input[$field] ?? '')) > $max) {
        $refuse = ['errorCode' => 'STRING_TOO_LONG', 'fields' => [$field], 'message' => "$field: data value too large (max length=$max)"];
    }
}
if ($object === 'Lead' && ($input['LastName'] ?? '') === '') {
    $refuse = ['errorCode' => 'REQUIRED_FIELD_MISSING', 'fields' => ['LastName'], 'message' => 'Required fields are missing: [LastName]'];
}
if ($refuse) {
    $db->exec('COMMIT');
    answer(400, [$refuse]);
}

$s = $db->prepare('SELECT n FROM records WHERE object = ? AND extid = ?');
$s->execute([$object, $extid]);
$found = $s->fetchAll(PDO::FETCH_COLUMN);
if (count($found) > 1) {
    $db->exec('COMMIT');
    answer(300, array_map(fn ($n) => "/services/data/v61.0/sobjects/$object/$n", $found));
}
if ($found) {
    $db->prepare('UPDATE records SET data = ? WHERE n = ?')->execute([json_encode($input), $found[0]]);
} else {
    $db->prepare('INSERT INTO records (object, extid, data) VALUES (?, ?, ?)')->execute([$object, $extid, json_encode($input)]);
}
$db->exec('COMMIT');

if ($fault === 'lose_answer') {
    // The record is saved; the connection ends before the promised answer arrives.
    header('Content-Length: 500');
    echo '{';
    exit;
}
answer($found ? 200 : 201, ['success' => true, 'created' => !$found]);
