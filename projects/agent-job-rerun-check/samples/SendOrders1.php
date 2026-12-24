<?php

namespace Samples\SendOrders1;

use App\Mail\OrderSent;
use App\Models\Order;
use App\Models\WalletEntry;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Mail;

class SendPaidOrdersToSupplier implements ShouldQueue
{
    use Queueable;

    public int $tries = 3;

    public function handle(): void
    {
        $orders = Order::where('status', 'paid')->get();

        foreach ($orders as $order) {
            $response = Http::post(config('services.supplier.url').'/orders', [
                'account' => $order->merchant->supplier_account,
                'sku' => $order->sku,
                'quantity' => $order->quantity,
                'ship_to' => $order->address,
            ]);

            WalletEntry::create([
                'merchant_id' => $order->merchant_id,
                'order_id' => $order->id,
                'cents' => -$order->cost_cents,
            ]);

            Mail::to($order->email)->send(new OrderSent($order));

            $order->update([
                'status' => 'sent',
                'supplier_ref' => $response->json('id'),
            ]);
        }
    }
}
