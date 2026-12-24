<?php

declare(strict_types=1);

namespace Desk;

use GraphQL\Error\DebugFlag;
use GraphQL\GraphQL;
use GraphQL\Language\AST\DocumentNode;
use GraphQL\Language\Parser;
use GraphQL\Type\Schema;
use GraphQL\Utils\BuildSchema;
use OrderHistory;

/** One small order database with the change under review answering GraphQL on top of it. */
final class Shop
{
    private const ORDER_FIELDS = 'id placedAt totalCents invoiceNumber';
    public const LIST_QUERY = 'query History($first: Int!, $after: String) { orders(first: $first, after: $after) { nodes { '
        . self::ORDER_FIELDS . ' } pageInfo { endCursor hasNextPage } } }';
    public const ONE_QUERY = 'query One($id: Int!) { order(id: $id) { ' . self::ORDER_FIELDS . ' } }';

    private static ?Schema $schema = null;
    /** @var array<string, DocumentNode> */
    private static array $parsed = [];
    private LoggedPdo $db;
    private SqlLog $log;

    /** @param list<array<string, mixed>> $orders */
    public function __construct(array $orders, string $changeFile)
    {
        $this->log = new SqlLog($changeFile);
        $this->db = new LoggedPdo($this->log);
        $this->db->exec((string) file_get_contents(__DIR__ . '/tables.sql'));
        foreach ($orders as $order) {
            $this->add($order);
        }
    }

    /** @param array<string, mixed> $order */
    public function add(array $order): void
    {
        $this->insert('INSERT OR IGNORE INTO companies VALUES (?, ?)', [$order['company'], 'Company ' . $order['company']]);
        $this->insert('INSERT INTO orders VALUES (?, ?, ?, ?)', [$order['id'], $order['company'], $order['placedAt'], $order['discountBp']]);
        foreach ($order['lines'] as $n => $line) {
            $this->insert('INSERT INTO order_lines VALUES (?, ?, ?, ?)', [$order['id'], $n + 1, $line['quantity'], $line['unitCents']]);
        }
        if ($order['invoice'] !== null) {
            $this->insert('INSERT INTO invoices VALUES (?, ?)', [$order['id'], $order['invoice']]);
        }
    }

    /**
     * @param array<string, mixed> $variables
     * @return array{variables: array<string, mixed>, response: array<string, mixed>, sql: list<array<string, mixed>>}
     */
    public function ask(string $query, array $variables, int $company): array
    {
        self::$schema ??= BuildSchema::build((string) file_get_contents(__DIR__ . '/schema.graphql'));
        $viewer = new Viewer($company);
        $history = new OrderHistory($this->db);
        $this->log->take();
        $root = [
            'orders' => static fn ($root, array $args) => $history->orders($viewer, $args['first'], $args['after'] ?? null),
            'order' => static fn ($root, array $args) => $history->order($viewer, $args['id']),
        ];
        // The two queries never change, so each is parsed and validated once per run, not thousands of times.
        $rules = isset(self::$parsed[$query]) ? [] : null;
        $document = self::$parsed[$query] ??= Parser::parse($query);
        $response = GraphQL::executeQuery(self::$schema, $document, $root, null, $variables, validationRules: $rules)
            ->toArray(DebugFlag::INCLUDE_DEBUG_MESSAGE);

        return ['variables' => $variables, 'response' => $response, 'sql' => $this->log->take()];
    }

    /** @param list<mixed> $values */
    private function insert(string $sql, array $values): void
    {
        $this->db->prepare($sql)->execute($values);
    }
}
