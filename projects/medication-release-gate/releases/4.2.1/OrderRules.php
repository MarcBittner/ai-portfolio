<?php

return static function (array $order): array {
    if (!$order['urgent']) {
        return $order['hour'] < 15
            ? ['route' => 'local pharmacy', 'hours' => 8]
            : ['route' => 'mail order', 'hours' => 24];
    }
    $open = !$order['weekend'] && $order['hour'] >= 7 && $order['hour'] < 18;
    return ['route' => $open ? 'local pharmacy' : 'on-call pharmacy', 'hours' => 2];
};
