<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('forms', function (Blueprint $t) {
            $t->integer('id')->primary();
            $t->string('name');
        });
        Schema::create('signups', function (Blueprint $t) {
            $t->integer('id')->primary();
            $t->integer('form')->index();
            $t->timestampTz('at')->index();
            $t->string('network', 60);
            $t->string('address', 60)->index();
            $t->decimal('seconds', 7, 1);
            $t->boolean('hidden');
            $t->string('outcome', 12);
            $t->integer('answered_after')->nullable()->comment('minutes until the confirmation link was pressed');
        });
        Schema::create('runs', function (Blueprint $t) {
            $t->uuid('id')->primary();
            $t->jsonb('pick');
            $t->float('give_up');
            $t->integer('step')->default(0);
            $t->timestampTz('created_at')->index();
        });
        Schema::create('decisions', function (Blueprint $t) {
            $t->foreignUuid('run_id')->constrained('runs')->cascadeOnDelete();
            $t->integer('signup_id');
            $t->integer('form');
            $t->string('state', 8)->comment('sent, blocked, left or released');
            $t->string('guard', 10)->nullable();
            $t->primary(['run_id', 'signup_id']);
        });
        // The stop rule writes here: from `at` on, this network is let through on this form.
        Schema::create('exceptions', function (Blueprint $t) {
            $t->foreignUuid('run_id')->constrained('runs')->cascadeOnDelete();
            $t->integer('form');
            $t->string('network', 60);
            $t->timestampTz('at');
            $t->integer('confirmed');
            $t->integer('let_through');
            $t->boolean('release_asked')->default(false);
            $t->primary(['run_id', 'form', 'network']);
        });
        // One row per message, written before the message leaves. It is what makes a second try safe.
        Schema::create('outbox', function (Blueprint $t) {
            $t->foreignUuid('run_id')->constrained('runs')->cascadeOnDelete();
            $t->integer('signup_id');
            $t->integer('form');
            $t->boolean('recorded')->default(false);
            $t->integer('tries')->default(0);
            $t->primary(['run_id', 'signup_id']);
        });
        // The stand-in for the mail service: it accepts each key once, as real ones do.
        Schema::create('mail_service', function (Blueprint $t) {
            $t->foreignUuid('run_id')->constrained('runs')->cascadeOnDelete();
            $t->integer('signup_id');
            $t->integer('asked')->default(1);
            $t->primary(['run_id', 'signup_id']);
        });
        Schema::create('jobs', function (Blueprint $t) {
            $t->id();
            $t->string('queue')->index();
            $t->longText('payload');
            $t->unsignedTinyInteger('attempts');
            $t->unsignedInteger('reserved_at')->nullable();
            $t->unsignedInteger('available_at');
            $t->unsignedInteger('created_at');
        });
    }
};
