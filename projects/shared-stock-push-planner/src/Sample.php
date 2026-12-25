<?php

declare(strict_types=1);

namespace StockPush;

final class Sample
{
    /** @return array{stock:string,products:string,channels:string,listings:string} */
    public static function tables(): array
    {
        $out = [];
        foreach (['stock', 'products', 'channels', 'listings'] as $table) {
            $out[$table] = (string) file_get_contents(__DIR__ . "/../sample/$table.csv");
        }
        return $out;
    }

    public static function input(): Input
    {
        return Input::read(...self::tables());
    }
}
