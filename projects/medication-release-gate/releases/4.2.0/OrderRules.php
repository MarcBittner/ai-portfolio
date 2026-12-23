<?php

return static function (array $order): array {
    if (!$order['urgent'] && $order['hour'] >= 15) {
        return ['route' => 'mail order', 'hours' => 24];
    }
    if (!$order['urgent']) {
        return ['route' => 'local pharmacy', 'hours' => 8];
    }
    if ($order['weekend'] || $order['hour'] >= 18) {
        return ['route' => 'on-call pharmacy', 'hours' => 2];
    }
    // A local pharmacy that is closed overnight fills the order when it opens at 7.
    return ['route' => 'local pharmacy', 'hours' => $order['hour'] < 7 ? 9 - $order['hour'] : 2];
};
