<?php

return static function (array $order): array {
    if ($order['urgent']) {
        $afterHours = $order['weekend'] || $order['hour'] < 7 || $order['hour'] >= 18;
        return ['route' => $afterHours ? 'on-call pharmacy' : 'local pharmacy', 'hours' => 2];
    }
    return $order['hour'] < 15
        ? ['route' => 'local pharmacy', 'hours' => 8]
        : ['route' => 'mail order', 'hours' => 24];
};
