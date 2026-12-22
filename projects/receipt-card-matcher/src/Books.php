<?php

declare(strict_types=1);

namespace Matcher;

final class Books
{
    public const ACCOUNTS = ['6100' => 'Meals', '6200' => 'Travel', '6300' => 'Office supplies', '6400' => 'Software', '6900' => 'Uncategorised'];
    public const CARD_ACCOUNT = '2100';

    public static function account(string $merchant): string
    {
        foreach (['6100' => 'cafe|bistro|tapas|restaurant|diner', '6200' => 'cab|hotel|air|parking|rail', '6300' => 'supply|office|paper', '6400' => 'software|cloud'] as $code => $words) {
            if (preg_match("/($words)/i", $merchant)) {
                return (string) $code;
            }
        }
        return '6900';
    }

    /** One balanced debit and credit pair per charge. */
    public static function csv(array $rows): string
    {
        $out = "date,account,debit,credit,memo,reference\n";
        foreach ($rows as $r) {
            $amount = Money::format($r['amount']);
            $memo = self::cell($r['cardholder'] . ' - ' . $r['merchant']);
            $ref = self::cell($r['id']);
            $out .= "{$r['date']},{$r['account']},$amount,,$memo,$ref\n";
            $out .= "{$r['date']}," . self::CARD_ACCOUNT . ",,$amount,$memo,$ref\n";
        }
        return $out;
    }

    /** Spreadsheets run cells that start with these characters as formulas. */
    public static function cell(string $s): string
    {
        if (preg_match('/^[=+\-@\t\r]/', $s)) {
            $s = "'" . $s;
        }
        return preg_match('/[",\r\n]/', $s) ? '"' . str_replace('"', '""', $s) . '"' : $s;
    }
}
