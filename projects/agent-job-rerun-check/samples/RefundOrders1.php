<?php

namespace Samples\RefundOrders1;

use App\Models\Order;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Support\Facades\Http;

class RefundCancelledOrders implements ShouldQueue
{
    use Queueable;

    public function handle(): void
    {
        $orders = Order::where('status', 'cancelled')->limit(50)->get();

        foreach ($orders as $order) {
            // Claim the order first, so that two workers never refund it twice.
            $claimed = Order::whereKey($order->id)
                ->where('status', 'cancelled')
                ->update(['status' => 'refunding']);

            if (! $claimed) {
                continue;
            }

            Http::timeout(10)
                ->post(config('services.payments.url').'/refunds', [
                    'charge' => $order->charge_id,
                    'cents' => $order->total_cents,
                ])
                ->throw();

            $order->update(['status' => 'refunded']);
        }
    }
}
