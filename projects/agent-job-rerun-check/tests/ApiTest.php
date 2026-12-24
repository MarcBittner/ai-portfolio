<?php

namespace Tests;

use App\Review\Facts;
use Illuminate\Http\Client\ConnectionException;
use Illuminate\Http\Client\Factory;
use Illuminate\Support\Facades\Http;

class ApiTest extends TestCase
{
    private function send(string $path, string $code, array $facts = [])
    {
        return $this->postJson($path, ['code' => $code, 'facts' => $facts + Facts::defaults()]);
    }

    private function model(string $answer, int $status = 200): void
    {
        config(['services.llm.url' => 'http://model.test']);
        Http::swap(new Factory);
        Http::fake(['model.test/*' => Http::response(['choices' => [['message' => ['content' => $answer]]]], $status)]);
    }

    public function test_health_and_samples(): void
    {
        $this->get('/health')->assertOk();
        $this->getJson('/api/samples')->assertOk()->assertJsonCount(5, 'samples')->assertJsonPath('model', false);
    }

    public function test_unreadable_code_and_bad_facts_are_explained(): void
    {
        $this->send('/api/review', 'class {')->assertStatus(422)->assertJsonPath('message', fn ($m) => str_contains($m, 'Line 1:'));
        $this->send('/api/review', '')->assertStatus(422);
        $this->send('/api/review', '<?php class A { function run() {} }')->assertStatus(422)->assertJsonPath('message', fn ($m) => str_contains($m, 'handle()'));
        $this->send('/api/review', '<?php '.str_repeat('a', 60_000))->assertStatus(422);
        $this->send('/api/review', $this->sample('SendOrders1'), ['items' => 'many'])->assertStatus(422)->assertJsonPath('message', fn ($m) => str_contains($m, 'Orders waiting'));
        $this->send('/api/review', $this->sample('SendOrders1'), ['tables' => 'orders lots'])->assertStatus(422)->assertJsonPath('message', fn ($m) => str_contains($m, 'line 1'));
        $this->call('POST', '/api/review', content: 'nonsense')->assertStatus(422);
    }

    public function test_pasted_code_is_never_run(): void
    {
        $file = sys_get_temp_dir().'/must-not-exist';
        $evil = $this->job("file_put_contents('$file', 'x'); Http::post('/a');");
        $this->send('/api/review', $evil)->assertOk();
        $this->send('/api/measure', $evil)->assertStatus(422);
        $this->send('/api/measure', $this->sample('SendOrders1').' // changed')->assertStatus(422);
        $this->assertFileDoesNotExist($file);
    }

    public function test_odd_code_does_not_break_the_reader(): void
    {
        foreach ([
            '', '$a = 1;', '$this->handle();', '$x = fn () => 1; $x();', 'Foo::bar(...); $this->foo(...);', 'foreach ([1, 2] as $i) { Http::post("/x/$i"); }',
            '$f = "get"; Http::$f("/a"); $order->$f();', 'while (true) { Order::first()->update([]); }', '[$a, $b] = foo(); $a->create();',
            'match (true) { default => Http::post("/a") };', 'Http::pool(fn ($p) => [$p->get("/a")]); DB::statement("x"); DB::transaction([$this, "x"]);',
            'Order::chunk(10, [$this, "x"]); Order::query()->each(fn ($o) => $o->delete());', 'if ($a = Order::where("x", 1)->exists()) {} elseif ($b) { return; } else { throw new Exception; }',
            'try { Http::post($url); } finally { DB::commit(); }', 'DB::beginTransaction(); Http::post("/a");',
        ] as $body) {
            $this->send('/api/review', $this->job($body))->assertOk();
        }
    }

    public function test_without_a_model_the_stored_try_is_shown_and_named_as_such(): void
    {
        $r = $this->send('/api/rewrite', $this->sample('SendOrders1'))->assertOk()->json();
        $this->assertSame('stored', $r['source']);
        $this->assertStringContainsString('No model is connected', $r['reason']);
        $this->assertSame($this->sample('SendOrders2'), $r['code']);
        $this->assertSame([true, false], array_column($r['checks'], 'ok'));

        $r = $this->send('/api/rewrite', $this->job("Http::post('/a');"))->assertOk()->json();
        $this->assertSame('none', $r['source']);
    }

    public function test_the_models_code_goes_through_the_same_review(): void
    {
        $this->model("Here:\n```php\n".$this->sample('SendOrders2')."\n```");
        $r = $this->send('/api/rewrite', $this->sample('SendOrders1'))->assertOk()->json();
        $this->assertSame('model', $r['source']);
        $this->assertSame('stop', $r['review']['verdict']);
        $this->assertFalse($r['checks'][1]['ok']);
    }

    public function test_a_model_that_drops_the_charge_is_caught(): void
    {
        $this->model("```php\n".preg_replace('/WalletEntry::create\(\[.*?\]\);/s', '', $this->sample('SendOrders1'))."\n```");
        $r = $this->send('/api/rewrite', $this->sample('SendOrders1'))->assertOk()->json();
        $this->assertFalse($r['checks'][0]['ok']);
        $this->assertStringContainsString('wallet_entries insert', $r['checks'][0]['text']);
    }

    public function test_a_broken_or_silent_model_falls_back(): void
    {
        foreach (['no code here', "```php\nclass {\n```"] as $answer) {
            $this->model($answer);
            $this->assertSame('stored', $this->send('/api/rewrite', $this->sample('SendOrders1'))->assertOk()->json('source'));
        }
        $this->model('x', 500);
        $this->assertStringContainsString('did not answer', $this->send('/api/rewrite', $this->sample('SendOrders1'))->json('reason'));
        Http::swap(new Factory);
        Http::fake(fn () => throw new ConnectionException('dead'));
        $this->assertSame('stored', $this->send('/api/rewrite', $this->sample('SendOrders1'))->assertOk()->json('source'));
    }

    public function test_the_brief_names_what_done_means(): void
    {
        $brief = $this->send('/api/review', $this->sample('RefundOrders1'))->json('brief');
        $this->assertStringContainsString('- When the worker dies right after line 22 (orders update) and the job runs again, POST /refunds happened exactly once.', $brief);
    }

    public function test_a_rewrite_that_was_not_fully_read_does_not_pass(): void
    {
        $this->model("```php\n".str_replace('$orders = ', "DB::insert('x');\n\$orders = ", $this->sample('RefundOrders2'))."\n```");
        $r = $this->send('/api/rewrite', $this->sample('RefundOrders1'))->assertOk()->json();
        $this->assertStringContainsString('could not read all of it', end($r['checks'])['text']);
        $this->assertFalse(end($r['checks'])['ok']);
    }

    public function test_code_that_would_take_too_long_is_refused_at_once(): void
    {
        $start = microtime(true);
        foreach ([
            str_repeat("Http::post('/a');", 2000), str_repeat("if (\$a) {", 4000).str_repeat("}", 4000), str_repeat('$this->handle();', 3000),
        ] as $body) {
            $this->send('/api/review', $this->job($body))->assertStatus(422);
        }
        $this->assertLessThan(5, microtime(true) - $start);
        $this->send('/api/review', $this->sample('SendOrders1'), ['tables' => ['x']])->assertStatus(422);
    }
}
