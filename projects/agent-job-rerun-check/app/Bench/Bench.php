<?php

namespace App\Bench;

use App\Models\Merchant;
use App\Models\Order;
use App\Models\WalletEntry;
use Illuminate\Database\Events\QueryExecuted;
use Illuminate\Database\Events\TransactionCommitted;
use Illuminate\Database\Events\TransactionCommitting;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Http\Client\Factory;
use Illuminate\Http\Client\Request;
use Illuminate\Mail\Events\MessageSending;
use Illuminate\Mail\Events\MessageSent;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Event;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;
use Illuminate\Support\Facades\Schema;

/**
 * Runs a sample job for real, against SQLite and a pretend supplier, breaks it at one step and runs it again.
 * It knows nothing about the simulator: it only counts what arrived.
 */
final class Bench
{
    private int $step = 0;

    private bool $watching = false;

    /** @var array<string, list<string>> path => accepted keys */
    private array $accepted = [];

    private int $mails = 0;

    private function __construct(private string $job, private string $kind, private int $at) {}

    /** @return array<string, int> */
    public static function run(string $job, string $kind, int $at, bool $uniqueWallet): array
    {
        $bench = new self($job, $kind, $at);
        $bench->prepare($uniqueWallet);
        $bench->watching = true;
        $bench->work();
        $bench->watching = false;
        if ($kind !== 'two') {
            $bench->work();
        }

        return ['wallet_entries insert' => WalletEntry::count(), 'OrderSent mail' => $bench->mails]
            + array_combine(array_map(fn ($p) => "POST $p", array_keys($bench->accepted)), array_map('count', $bench->accepted));
    }

    private function work(): void
    {
        $id = Order::value('id');
        $takesId = (new \ReflectionClass($this->job))->getConstructor() !== null;
        try {
            ($takesId ? new $this->job($id) : new $this->job)->handle();
        } catch (WorkerKilled|\Exception) {
            while (DB::transactionLevel() > 0 && ! $this->nested) {
                DB::rollBack();
            }
        }
    }

    private bool $nested = false;

    private function prepare(bool $uniqueWallet): void
    {
        DB::purge();
        Log::setDefaultDriver('null');
        Http::swap(new Factory);
        Schema::create('merchants', function (Blueprint $t) {
            $t->id();
            $t->string('supplier_account');
            $t->timestamps();
        });
        Schema::create('orders', function (Blueprint $t) {
            $t->id();
            $t->foreignId('merchant_id');
            $t->string('status')->index();
            foreach (['number', 'sku', 'address', 'email', 'charge_id', 'supplier_ref'] as $c) {
                $t->string($c)->nullable();
            }
            foreach (['quantity', 'cost_cents', 'total_cents'] as $c) {
                $t->integer($c)->default(1);
            }
            $t->timestamps();
        });
        Schema::create('wallet_entries', function (Blueprint $t) use ($uniqueWallet) {
            $t->id();
            $t->foreignId('merchant_id');
            $column = $t->foreignId('order_id');
            $uniqueWallet ? $column->unique() : $column->index();
            $t->integer('cents');
            $t->timestamps();
        });
        $merchant = Merchant::create(['supplier_account' => 'S-1']);
        Order::create(['merchant_id' => $merchant->id, 'number' => 'N-1001', 'sku' => 'MUG', 'address' => '1 Test Street',
            'email' => 'buyer@example.test', 'charge_id' => 'ch_1', 'status' => str_contains($this->job, 'Refund') ? 'cancelled' : 'paid']);

        $writes = fn (string $sql) => (bool) preg_match('/^\s*(insert|update|delete)/i', $sql);
        DB::connection()->beforeExecuting(fn ($sql) => $writes($sql) && $this->before());
        Event::forget(QueryExecuted::class);
        foreach ([TransactionCommitting::class, TransactionCommitted::class, MessageSending::class, MessageSent::class] as $event) {
            Event::forget($event);
        }
        DB::connection()->listen(fn (QueryExecuted $q) => $writes($q->sql) && $this->after());
        Event::listen(TransactionCommitting::class, fn () => $this->before());
        Event::listen(TransactionCommitted::class, fn () => $this->after());
        Event::listen(MessageSending::class, function () {
            $this->before();
        });
        Event::listen(MessageSent::class, function () {
            $this->mails++;
            $this->after();
        });
        Http::fake(function (Request $request) {
            $this->before();
            if ($this->watching && $this->kind === 'refuse' && $this->step === $this->at) {
                return Http::response(['error' => 'no'], 500);
            }
            $path = parse_url($request->url(), PHP_URL_PATH);
            $key = $request->header('Idempotency-Key')[0] ?? uniqid('call', true);
            $this->accepted[$path] ??= [];
            if (! in_array($key, $this->accepted[$path], true)) {
                $this->accepted[$path][] = $key;
            }
            $this->after();

            return Http::response(['id' => 'sup-1']);
        });
    }

    private function before(): void
    {
        if (! $this->watching) {
            return;
        }
        $this->step++;
        if ($this->kind === 'two' && $this->step === $this->at) {
            $this->watching = false;
            $this->nested = true;
            $this->work();
            $this->nested = false;
            $this->watching = true;
        }
    }

    private function after(): void
    {
        if ($this->watching && $this->kind === 'kill' && $this->step === $this->at) {
            throw new WorkerKilled;
        }
    }
}
