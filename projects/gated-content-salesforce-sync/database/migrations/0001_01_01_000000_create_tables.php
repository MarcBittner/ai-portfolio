<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('users', function (Blueprint $t) {
            $t->id();
            $t->string('first_name', 40);
            $t->string('last_name', 80);
            $t->string('email', 120)->unique();
            $t->string('password');
            $t->string('role', 10)->default('reader');
            $t->string('organisation', 120);
            $t->string('org_type', 30);
            $t->string('state', 20);
            $t->string('job_function', 30);
            $t->rememberToken();
            $t->timestamps();
        });
        Schema::create('articles', function (Blueprint $t) {
            $t->id();
            $t->string('slug', 80)->unique();
            $t->string('title', 140);
            $t->string('summary', 300);
            $t->text('body');
            $t->boolean('published')->default(true);
            $t->timestamps();
        });
        Schema::create('sponsorships', function (Blueprint $t) {
            $t->id();
            $t->foreignId('article_id')->constrained();
            $t->string('sponsor', 80);
            $t->unsignedInteger('lead_goal');
            $t->date('starts_on');
            $t->date('ends_on');
        });
        Schema::create('leads', function (Blueprint $t) {
            $t->id();
            $t->foreignId('sponsorship_id')->constrained();
            $t->string('campaign_key', 140)->unique();
            $t->string('email', 120);
            $t->string('first_name', 40);
            $t->string('last_name', 80);
            $t->string('organisation', 120);
            $t->string('state', 20);
            $t->string('job_function', 30);
            $t->string('status', 15);
            $t->unsignedInteger('attempts')->default(0);
            $t->string('salesforce_id', 18)->nullable();
            $t->string('error_code', 60)->nullable();
            $t->string('error_message')->nullable();
            $t->string('error_field', 40)->nullable();
            $t->timestamps();
            $t->index(['sponsorship_id', 'status']);
        });
        Schema::create('salesforce_leads', function (Blueprint $t) {
            $t->string('external_key', 140)->primary();
            $t->string('salesforce_id', 18);
            $t->text('payload');
        });
    }
};
