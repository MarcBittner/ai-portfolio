<?php

namespace Samples\SendOrders3;

use App\Mail\OrderSent;
use App\Models\Order;
use App\Models\WalletEntry;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Mail;

class QueuePaidOrders implements ShouldQueue
{
    use Queueable;

    public function handle(): void
    {
        Order::where('status', 'paid')->lazyById(500)->each(function (Order $order) {
            SendOrderToSupplier::dispatch($order->id);
        });
    }
}

class SendOrderToSupplier implements ShouldQueue
{
    use Queueable;

    public int $tries = 5;

    public function __construct(public int $orderId) {}

    public function handle(): void
    {
        $order = Order::with('merchant')->findOrFail($this->orderId);

        if ($order->status !== 'paid') {
            return;
        }

        $response = Http::timeout(10)
            ->withHeaders(['Idempotency-Key' => 'order-'.$order->id])
            ->post(config('services.supplier.url').'/orders', [
                'account' => $order->merchant->supplier_account,
                'sku' => $order->sku,
                'quantity' => $order->quantity,
                'ship_to' => $order->address,
            ])
            ->throw();

        WalletEntry::firstOrCreate(
            ['order_id' => $order->id],
            ['merchant_id' => $order->merchant_id, 'cents' => -$order->cost_cents],
        );

        Mail::to($order->email)->send(new OrderSent($order));

        $order->update([
            'status' => 'sent',
            'supplier_ref' => $response->json('id'),
        ]);
    }
}
