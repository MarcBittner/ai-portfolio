<?php

declare(strict_types=1);

namespace Matcher;

use PDO;

final class Store
{
    public function __construct(private readonly PDO $db)
    {
        $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
        $db->setAttribute(PDO::ATTR_DEFAULT_FETCH_MODE, PDO::FETCH_ASSOC);
        $db->exec('PRAGMA busy_timeout = 5000');
        $db->exec('CREATE TABLE IF NOT EXISTS charges (id TEXT PRIMARY KEY, date TEXT NOT NULL, merchant TEXT NOT NULL,
            amount INTEGER NOT NULL, currency TEXT NOT NULL, cardholder TEXT NOT NULL, exported INTEGER NOT NULL DEFAULT 0)');
        $db->exec('CREATE TABLE IF NOT EXISTS receipts (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, merchant TEXT, date TEXT,
            total INTEGER, currency TEXT NOT NULL, read_by TEXT NOT NULL, status TEXT NOT NULL DEFAULT \'review\', reason TEXT NOT NULL DEFAULT \'\',
            candidates TEXT NOT NULL DEFAULT \'[]\', charge_id TEXT UNIQUE REFERENCES charges(id), note TEXT NOT NULL DEFAULT \'\')');
    }

    public function reset(): void
    {
        $this->db->exec('DELETE FROM receipts');
        $this->db->exec('DELETE FROM charges');
        $this->db->exec("DELETE FROM sqlite_sequence WHERE name = 'receipts'");
        $this->import(Sample::FEED);
        foreach (Sample::RECEIPTS as $text) {
            $this->addReceipt($text);
        }
    }

    /** @return array{added:int,already:int} Re-importing a feed never creates a second copy of a charge. */
    public function import(string $csv): array
    {
        $lines = array_values(array_filter(array_map('trim', preg_split('/\R/', $csv) ?: [])));
        if (($lines[0] ?? '') !== 'txn_id,date,merchant,amount,currency,cardholder') {
            throw new \InvalidArgumentException('The first line must be: txn_id,date,merchant,amount,currency,cardholder');
        }
        if (count($lines) > 201) {
            throw new \InvalidArgumentException('Import at most 200 rows at a time.');
        }
        $rows = [];
        foreach (array_slice($lines, 1) as $n => $line) {
            $c = array_map('trim', str_getcsv($line, ',', '"', ''));
            $cents = count($c) === 6 ? Money::cents($c[3]) : null;
            if ($cents === null || $cents <= 0 || !preg_match('/^[\w-]{1,40}$/', $c[0]) || !Reader::validDate($c[1]) || !preg_match('/^[A-Z]{3}$/', $c[4]) || $c[2] === '') {
                throw new \InvalidArgumentException('Row ' . ($n + 2) . ' is not valid. Nothing was imported.');
            }
            $rows[] = [$c[0], $c[1], mb_substr($c[2], 0, 80), $cents, $c[4], mb_substr($c[5], 0, 60)];
        }
        $insert = $this->db->prepare('INSERT OR IGNORE INTO charges (id, date, merchant, amount, currency, cardholder) VALUES (?,?,?,?,?,?)');
        $added = 0;
        foreach ($rows as $row) {
            $insert->execute($row);
            $added += $insert->rowCount();
        }
        if ($added > 0) {
            $this->rematch();
        }
        return ['added' => $added, 'already' => count($rows) - $added];
    }

    public function addReceipt(string $text): int
    {
        $text = trim($text);
        if ($text === '' || mb_strlen($text) > 2000) {
            throw new \InvalidArgumentException('Paste the receipt text, up to 2000 characters.');
        }
        if ((int) $this->db->query('SELECT COUNT(*) FROM receipts')->fetchColumn() >= 100) {
            throw new \InvalidArgumentException('The demo holds 100 receipts. Press Reset sample data.');
        }
        $f = Reader::byRules($text);
        $this->db->prepare('INSERT INTO receipts (text, merchant, date, total, currency, read_by) VALUES (?,?,?,?,?,?)')
            ->execute([$text, $f['merchant'], $f['date'], $f['total'], $f['currency'], 'rules']);
        $id = (int) $this->db->lastInsertId();
        $this->match($id);
        return $id;
    }

    public function receipt(int $id): array
    {
        $q = $this->db->prepare('SELECT * FROM receipts WHERE id = ?');
        $q->execute([$id]);
        return $q->fetch() ?: throw new \OutOfRangeException('No such receipt.');
    }

    private function open(): array
    {
        return $this->db->query('SELECT c.* FROM charges c LEFT JOIN receipts r ON r.charge_id = c.id WHERE r.id IS NULL ORDER BY c.date, c.id')->fetchAll();
    }

    private function duplicateOf(array $r): ?int
    {
        $q = $this->db->prepare('SELECT id, merchant FROM receipts WHERE id < ? AND date = ? AND total = ? AND currency = ?');
        $q->execute([$r['id'], $r['date'], $r['total'], $r['currency']]);
        foreach ($q->fetchAll() as $other) {
            if (Reader::squash((string) $other['merchant']) === Reader::squash((string) $r['merchant'])) {
                return (int) $other['id'];
            }
        }
        return null;
    }

    private function match(int $id): void
    {
        $r = $this->receipt($id);
        if (in_array($r['status'], ['approved', 'rejected'], true) || $this->isExported($r['charge_id'])) {
            return;
        }
        $this->set($id, ['charge_id' => null]);
        $problems = Reader::problems($r['text'], $r);
        if ($problems !== []) {
            $this->set($id, ['status' => 'review', 'reason' => implode(' ', $problems), 'candidates' => '[]']);
            return;
        }
        if (($dup = $this->duplicateOf($r)) !== null) {
            $this->set($id, ['status' => 'review', 'reason' => "Looks like a second copy of receipt R$dup.", 'candidates' => '[]']);
            return;
        }
        $d = Matching::decide($r, $this->open());
        $this->set($id, ['status' => $d['auto'] === null ? 'review' : 'matched', 'reason' => $d['reason'],
            'candidates' => json_encode($d['candidates']), 'charge_id' => $d['auto']]);
    }

    private function rematch(): void
    {
        foreach ($this->db->query("SELECT id FROM receipts WHERE status = 'review' ORDER BY id")->fetchAll() as $r) {
            $this->match((int) $r['id']);
        }
    }

    private function set(int $id, array $values): void
    {
        $sql = implode(', ', array_map(fn ($k) => "$k = ?", array_keys($values)));
        $this->db->prepare("UPDATE receipts SET $sql WHERE id = ?")->execute([...array_values($values), $id]);
    }

    private function isExported(?string $chargeId): bool
    {
        $q = $this->db->prepare('SELECT exported FROM charges WHERE id = ?');
        $q->execute([$chargeId]);
        return (bool) $q->fetchColumn();
    }

    private function editable(int $id): array
    {
        $r = $this->receipt($id);
        if ($this->isExported($r['charge_id'])) {
            throw new \InvalidArgumentException('This receipt is already in the accounting export and is locked.');
        }
        return $r;
    }

    /** A model reading replaces the current one only when the receipt text backs every field. */
    public function applyReading(int $id, array $reading): array
    {
        $r = $this->editable($id);
        $problems = Reader::problems($r['text'], $reading);
        $rules = Reader::byRules($r['text']);
        if ($problems === [] && $reading['currency'] !== $rules['currency']) {
            $problems[] = "The reading says {$reading['currency']} but the receipt shows {$rules['currency']}.";
        }
        if ($problems === []) {
            $this->set($id, ['merchant' => $reading['merchant'], 'date' => $reading['date'], 'total' => $reading['total'],
                'currency' => $reading['currency'], 'read_by' => 'AI']);
            $this->match($id);
        }
        return $problems;
    }

    public function attach(int $id, string $chargeId, string $note): void
    {
        $this->editable($id);
        $note = trim($note);
        if ($note === '') {
            throw new \InvalidArgumentException('Write why this is the right charge before attaching it.');
        }
        if (!in_array($chargeId, array_column($this->open(), 'id'), true)) {
            throw new \InvalidArgumentException('Pick a card charge that has no receipt yet.');
        }
        $this->set($id, ['status' => 'approved', 'charge_id' => $chargeId, 'note' => mb_substr($note, 0, 200)]);
        $this->rematch();
    }

    public function reject(int $id, string $note): void
    {
        $this->editable($id);
        $this->set($id, ['status' => 'rejected', 'charge_id' => null, 'note' => mb_substr(trim($note), 0, 200)]);
        $this->rematch();
    }

    /** @return array{count:int,csv:string} Each charge is exported once. */
    public function export(): array
    {
        $this->db->exec('BEGIN IMMEDIATE');
        $rows = $this->db->query('SELECT c.* FROM charges c JOIN receipts r ON r.charge_id = c.id WHERE c.exported = 0 ORDER BY c.date, c.id')->fetchAll();
        foreach ($rows as &$row) {
            $row['account'] = Books::account($row['merchant']);
            $this->db->prepare('UPDATE charges SET exported = 1 WHERE id = ?')->execute([$row['id']]);
        }
        unset($row);
        $this->db->exec('COMMIT');
        return ['count' => count($rows), 'csv' => Books::csv($rows)];
    }

    public function state(): array
    {
        $receipts = array_map(function ($r) {
            $r['candidates'] = json_decode($r['candidates'], true);
            $r['locked'] = $this->isExported($r['charge_id']);
            return $r;
        }, $this->db->query('SELECT * FROM receipts ORDER BY id')->fetchAll());
        $charges = array_map(function ($c) {
            $c['account'] = Books::account($c['merchant']) . ' ' . Books::ACCOUNTS[Books::account($c['merchant'])];
            return $c;
        }, $this->db->query('SELECT c.*, r.id AS receipt_id FROM charges c LEFT JOIN receipts r ON r.charge_id = c.id ORDER BY c.date, c.id')->fetchAll());
        return ['charges' => $charges, 'receipts' => $receipts, 'sampleFeed' => Sample::FEED];
    }
}
