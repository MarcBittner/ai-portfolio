<?php
/**
 * Makes one week of made-up form requests from made-up homes, with the truth beside each one.
 *
 * Usage: php data/generate.php <seed> <names.json> > week.json
 */

[$seed, $names_file] = [(int) ($argv[1] ?? 1), $argv[2] ?? __DIR__ . '/names-week1.json'];
$names = json_decode(file_get_contents($names_file), true, 512, JSON_THROW_ON_ERROR);
mt_srand($seed);

// How many homes of each kind. The counts on the page depend on this mix.
const MIX = [
    'couple_email' => 6, 'couple_phone' => 6, 'couple_both' => 3, 'child_two_parents' => 3, 'father_son' => 2,
    'same_again' => 15, 'nickname' => 6, 'typo' => 5, 'new_email' => 6, 'new_phone' => 4, 'initial' => 2,
    'namesakes' => 4, 'relative_too' => 2, 'new_both' => 2,
];
const TOTAL = 240;
const ADS = [
    ['google', 'cpc', 'fall-safety'], ['facebook', 'paid_social', 'living-alone'], ['newsletter', 'email', 'december'],
    ['bing', 'cpc', 'watch'], ['', '', ''],
];

function pick(array $list)
{
    return $list[mt_rand(0, count($list) - 1)];
}

$used = ['email' => [], 'phone' => [], 'name' => []];

function person(array $names, string $gender, string $last): array
{
    global $used;
    do {
        $first = pick($names[$gender]);
    } while (isset($used['name']["$first $last"]));
    $used['name']["$first $last"] = true;
    return ['first' => $first, 'last' => $last];
}

function email(string $local): string
{
    global $used;
    $local = strtolower(preg_replace('/[^A-Za-z.]/', '', $local));
    $n = '';
    do {
        $address = $local . $n . '@example.' . pick(['com', 'net', 'org']);
        $n = mt_rand(2, 99);
    } while (isset($used['email'][$address]));
    $used['email'][$address] = true;
    return $address;
}

function phone(): string
{
    global $used;
    do {
        // 555-0100 to 555-0199 are kept free for made-up numbers.
        $digits = mt_rand(201, 989) . '55501' . sprintf('%02d', mt_rand(0, 99));
    } while (isset($used['phone'][$digits]));
    $used['phone'][$digits] = true;
    return $digits;
}

/** People type the same number and address in many ways. */
function typed_phone(string $d): string
{
    [$a, $b, $c] = [substr($d, 0, 3), substr($d, 3, 3), substr($d, 6)];
    return pick(["($a) $b-$c", "$a-$b-$c", "$a $b $c", "$a.$b.$c", "+1 $a $b $c", "1-$a-$b-$c", $d]);
}

function typed_email(string $e): string
{
    return pick([$e, $e, $e, ucfirst($e), strtoupper($e), " $e "]);
}

function typo(string $s): string
{
    $i = mt_rand(1, strlen($s) - 2);
    if ($s[$i] !== $s[$i + 1]) {
        [$s[$i], $s[$i + 1]] = [$s[$i + 1], $s[$i]];
        return $s;
    }
    return substr($s, 0, $i) . substr($s, $i + 1);
}

$people = 0;
$requests = [];
$add = function (int $who, string $kind, array $p, string $mail, string $tel, string $street, int $at, string $wearer = '', array $also = []) use (&$requests) {
    $requests[] = [
        'at' => $at, 'first_name' => $p['first'], 'last_name' => $p['last'], 'email' => typed_email($mail),
        'phone' => typed_phone($tel), 'street' => $street, 'wearer' => $wearer,
        'truth' => ['person' => $who, 'kind' => $kind] + $also,
    ];
};

$monday = gmmktime(8, 0, 0, 12, 21, 2026);
$street = fn () => mt_rand(3, 980) . ' ' . pick($names['streets']);
$two_times = function () use ($monday) {
    $a = $monday + mt_rand(0, 5 * 86400);
    return [$a, $a + mt_rand(1800, 86400)];
};

$homes = [];
foreach (MIX as $kind => $count) {
    for ($i = 0; $i < $count; $i++) {
        $homes[] = $kind;
    }
}

foreach ($homes as $kind) {
    $last = pick($names['last']);
    $s = $street();
    [$t1, $t2] = $two_times();
    $g = pick(['women', 'men']);
    switch ($kind) {
        case 'couple_email':
        case 'couple_phone':
        case 'couple_both':
            $a = person($names, 'men', $last);
            $b = person($names, 'women', $last);
            if (mt_rand(0, 1)) {
                [$a, $b] = [$b, $a];
            }
            $ea = email($a['first'] . '.' . $last);
            $eb = $kind === 'couple_phone' ? email($b['first'] . '.' . $last) : $ea;
            $pa = phone();
            $pb = $kind === 'couple_email' ? phone() : $pa;
            $add(++$people, $kind, $a, $ea, $pa, $s, $t1, '', ['relation' => in_array($a['first'], $names['men'], true) ? 'husband' : 'wife']);
            $add(++$people, $kind, $b, $eb, $pb, $s, $t2, '', ['relation' => in_array($b['first'], $names['men'], true) ? 'husband' : 'wife']);
            break;
        case 'child_two_parents':
            $child = person($names, $g, $last);
            [$e, $p] = [email($child['first'] . '.' . $last), phone()];
            $add(++$people, $kind, $child, $e, $p, $s, $t1, pick($names['women']));
            $add(++$people, $kind, $child, $e, $p, $s, $t2, pick($names['men']));
            break;
        case 'father_son':
            $a = person($names, 'men', $last);
            [$e, $p] = [email($last . '.family'), phone()];
            $add(++$people, $kind, ['first' => $a['first'], 'last' => "$last Sr."], $e, $p, $s, $t1);
            $add(++$people, $kind, ['first' => $a['first'], 'last' => "$last Jr."], $e, $p, $s, $t2);
            break;
        case 'initial':
            $a = person($names, 'women', $last);
            $b = person($names, 'men', $last);
            $e = email($last . '.house');
            [$pa, $pb] = [phone(), phone()];
            $add(++$people, $kind, $a, $e, $pa, $s, $t1);
            $wife = $people;
            $add(++$people, $kind, $b, $e, $pb, $s, $t1 + 3600);
            $add($wife, $kind, ['first' => $a['first'][0] . '.', 'last' => $last], $e, phone(), $s, $t2 + 3600);
            break;
        case 'namesakes':
            $a = person($names, $g, $last);
            $add(++$people, $kind, $a, email($a['first'] . '.' . $last), phone(), $s, $t1);
            $add(++$people, $kind, $a, email($a['first'][0] . $last), phone(), $street(), $t2);
            break;
        case 'nickname':
            [$full, $short] = pick($names['nicknames']);
            $a = ['first' => $full, 'last' => $last];
            [$e, $p] = [email($full . '.' . $last), phone()];
            $add(++$people, $kind, $a, $e, $p, $s, $t1);
            $add($people, $kind, ['first' => $short, 'last' => $last], $e, $p, $s, $t2);
            break;
        case 'relative_too':
            $parent = person($names, 'women', $last);
            $child = person($names, 'men', $last);
            $p = phone();
            $add(++$people, $kind, $parent, email($parent['first'] . '.' . $last), $p, $s, $t1);
            $add($people, $kind, $child, email($child['first'] . '.' . $last), $p, $s, $t2, $parent['first']);
            break;
        default:
            $a = person($names, $g, $last);
            [$e, $p] = [email($a['first'] . '.' . $last), phone()];
            $add(++$people, $kind, $a, $e, $p, $s, $t1);
            $b = $a;
            if ($kind === 'typo') {
                $b['last'] = typo($last);
            }
            if ($kind === 'new_email' || $kind === 'new_both') {
                $e = email($a['first'][0] . '.' . $last);
            }
            if ($kind === 'new_phone' || $kind === 'new_both') {
                $p = phone();
            }
            $add($people, $kind, $b, $e, $p, $s, $t2);
    }
}

while (count($requests) < TOTAL) {
    $g = pick(['women', 'women', 'men']);
    $a = person($names, $g, pick($names['last']));
    $add(++$people, 'once', $a, email($a['first'] . '.' . $a['last']), phone(), $street(), $monday + mt_rand(0, 6 * 86400));
}

usort($requests, fn ($a, $b) => [$a['at'], $a['email']] <=> [$b['at'], $b['email']]);
foreach ($requests as $n => &$r) {
    $hex = md5("$seed/$n");
    $id = sprintf('%s-%s-4%s-a%s-%s', substr($hex, 0, 8), substr($hex, 8, 4), substr($hex, 13, 3), substr($hex, 17, 3), substr($hex, 20, 12));
    [$source, $medium, $campaign] = pick(ADS);
    $r = ['submission_id' => $id, 'at' => gmdate('Y-m-d H:i:s', $r['at'])] + array_diff_key($r, ['at' => 1])
        + ['utm_source' => $source, 'utm_medium' => $medium, 'utm_campaign' => $campaign];
}
unset($r);

echo json_encode(['seed' => $seed, 'made_up' => true, 'mix' => MIX, 'people' => $people, 'requests' => $requests], JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES), "\n";
