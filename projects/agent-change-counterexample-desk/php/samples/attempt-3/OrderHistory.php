<?php

declare(strict_types=1);

use Desk\Viewer;

/** Answers Query.orders and Query.order for the signed-in buyer. */
final class OrderHistory
{
    public function __construct(private PDO $db)
    {
    }

    public function orders(Viewer $viewer, int $first, ?string $after): array
    {
        $where = 'o.company_id = :company';
        $params = ['company' => $viewer->companyId];
        if ($after !== null) {
            [$placedAt, $id] = explode('|', base64_decode($after));
            $where .= ' AND (o.placed_at < :at OR (o.placed_at = :at AND o.id < :id))';
            $params += ['at' => $placedAt, 'id' => (int) $id];
        }

        // One row more than asked for tells us whether there is a next page.
        $rows = $this->load($where, $params, $first + 1);
        $hasNextPage = count($rows) > $first;
        $rows = array_slice($rows, 0, $first);
        $last = end($rows);

        return [
            'nodes' => $rows,
            'pageInfo' => [
                'endCursor' => $last ? base64_encode($last['placedAt'] . '|' . $last['id']) : null,
                'hasNextPage' => $hasNextPage,
            ],
        ];
    }

    public function order(Viewer $viewer, int $id): ?array
    {
        $where = 'o.id = :id AND o.company_id = :company';

        return $this->load($where, ['id' => $id, 'company' => $viewer->companyId], 1)[0] ?? null;
    }

    private function load(string $where, array $params, int $limit): array
    {
        $query = $this->db->prepare(
            "SELECT o.id, o.placed_at, o.discount_bp, i.number
             FROM orders o LEFT JOIN invoices i ON i.order_id = o.id
             WHERE $where
             ORDER BY o.placed_at DESC, o.id DESC LIMIT $limit"
        );
        $query->execute($params);
        $orders = $query->fetchAll();
        $lines = $this->linesOf(array_column($orders, 'id'));

        return array_map(fn (array $o) => [
            'id' => $o['id'],
            'placedAt' => $o['placed_at'],
            'totalCents' => $this->total($lines[$o['id']] ?? [], $o['discount_bp']),
            'invoiceNumber' => $o['number'],
        ], $orders);
    }

    private function linesOf(array $orderIds): array
    {
        if ($orderIds === []) {
            return [];
        }
        $marks = implode(',', array_fill(0, count($orderIds), '?'));
        $query = $this->db->prepare("SELECT order_id, quantity, unit_cents FROM order_lines WHERE order_id IN ($marks)");
        $query->execute($orderIds);

        return $query->fetchAll(PDO::FETCH_GROUP);
    }

    private function total(array $lines, int $discountBp): int
    {
        $total = 0;
        foreach ($lines as $line) {
            $net = $line['quantity'] * $line['unit_cents'] * (10000 - $discountBp);
            $total += intdiv($net + 5000, 10000);
        }

        return $total;
    }
}
