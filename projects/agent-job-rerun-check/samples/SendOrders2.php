<?php

namespace Samples\SendOrders2;

use App\Mail\OrderSent;
use App\Models\Order;
use App\Models\WalletEntry;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Mail;
use Illuminate\Support\Str;

class SendPaidOrdersToSupplier implements ShouldQueue
{
    use Queueable;

    public int $tries = 3;

    public function handle(): void
    {
        Order::where('status', 'paid')->with('merchant')->chunk(100, function ($orders) {
            foreach ($orders as $order) {
                // All or nothing: if any step fails, the order is rolled back.
                DB::transaction(function () use ($order) {
                    $response = Http::timeout(10)
                        ->withHeaders(['Idempotency-Key' => (string) Str::uuid()])
                        ->post(config('services.supplier.url').'/orders', [
                            'account' => $order->merchant->supplier_account,
                            'sku' => $order->sku,
                            'quantity' => $order->quantity,
                            'ship_to' => $order->address,
                        ])
                        ->throw();

                    WalletEntry::create([
                        'merchant_id' => $order->merchant_id,
                        'order_id' => $order->id,
                        'cents' => -$order->cost_cents,
                    ]);

                    $order->update([
                        'status' => 'sent',
                        'supplier_ref' => $response->json('id'),
                    ]);
                });

                Mail::to($order->email)->send(new OrderSent($order));
            }
        });
    }
}
