<?php

namespace Samples\RefundOrders2;

use App\Models\Order;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Http\Client\RequestException;
use Illuminate\Support\Facades\Http;

class RefundCancelledOrders implements ShouldQueue
{
    use Queueable;

    public function handle(): void
    {
        $orders = Order::where('status', 'cancelled')->limit(50)->get();

        foreach ($orders as $order) {
            try {
                Http::timeout(10)
                    ->withHeaders(['Idempotency-Key' => 'refund-'.$order->id])
                    ->post(config('services.payments.url').'/refunds', [
                        'charge' => $order->charge_id,
                        'cents' => $order->total_cents,
                    ])
                    ->throw();
            } catch (RequestException $e) {
                report($e);

                continue;
            }

            $order->update(['status' => 'refunded']);
        }
    }
}
