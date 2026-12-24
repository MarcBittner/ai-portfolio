<?php

namespace App\Jobs;

use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Support\Facades\DB;

/** Sends the confirmation email to people the network limit held by mistake, once each, even if a worker dies. */
final class SendHeld implements ShouldQueue
{
    use Queueable;

    public int $tries = 5;

    public function __construct(
        public readonly string $run,
        public readonly int $form,
        public readonly string $network,
        public readonly bool $killHalfway,
    ) {}

    public function handle(): void
    {
        $held = DB::table('decisions as d')->join('signups as s', 's.id', '=', 'd.signup_id')
            ->where(['d.run_id' => $this->run, 'd.form' => $this->form, 'd.guard' => 'network', 's.network' => $this->network])
            ->orderBy('d.signup_id')->get(['d.signup_id', 'd.state']);
        foreach ($held as $n => $row) {
            if ($row->state === 'released') {
                continue;
            }
            $key = ['run_id' => $this->run, 'signup_id' => $row->signup_id];
            DB::insert('INSERT INTO outbox (run_id, signup_id, form, tries) VALUES (?, ?, ?, 1)
                ON CONFLICT (run_id, signup_id) DO UPDATE SET tries = outbox.tries + 1', [$this->run, $row->signup_id, $this->form]);
            // The key goes with the message. The mail service sends each key once, however often it is asked.
            DB::insert('INSERT INTO mail_service (run_id, signup_id) VALUES (?, ?)
                ON CONFLICT (run_id, signup_id) DO UPDATE SET asked = mail_service.asked + 1', array_values($key));
            // The worst moment to die: the service has the message and nobody here has written that down.
            if ($this->killHalfway && $this->attempts() === 1 && $n === intdiv($held->count(), 2)) {
                posix_kill(getmypid(), SIGKILL);
            }
            DB::transaction(function () use ($key) {
                DB::table('outbox')->where($key)->update(['recorded' => true]);
                DB::table('decisions')->where($key)->update(['state' => 'released']);
            });
        }
    }
}
