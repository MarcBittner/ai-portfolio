<?php

namespace Tests\Feature;

use App\Models\Article;
use App\Models\Lead;
use Tests\TestCase;

class ReaderTest extends TestCase
{
    private function reader(array $with = []): array
    {
        return $with + [
            'first_name' => 'Nora', 'last_name' => 'Quist', 'email' => 'nora@lakeside.example', 'password' => 'long-enough-pw',
            'organisation' => 'Lakeside County', 'org_type' => 'Local government', 'state' => 'MN', 'job_function' => 'IT',
        ];
    }

    public function test_paper_body_is_gated_behind_sign_in(): void
    {
        $this->assertNull($this->getJson('/api/articles')->json('0.body'));
        $this->postJson('/api/register', $this->reader())->assertOk()->assertJsonPath('user.role', 'reader');
        $this->assertNotNull($this->getJson('/api/articles')->json('0.body'));
    }

    public function test_a_government_download_becomes_one_salesforce_lead_however_often_it_is_repeated(): void
    {
        $this->postJson('/api/register', $this->reader());
        $this->postJson('/api/articles/'.Article::first()->id.'/download')->assertOk()->assertJsonPath('lead.status', 'synced');
        $this->postJson('/api/articles/'.Article::first()->id.'/download')->assertOk();

        $this->assertSame(1, Lead::where('email', 'nora@lakeside.example')->count());
    }

    public function test_a_private_company_reader_is_not_sent_to_the_sponsor(): void
    {
        $this->postJson('/api/register', $this->reader(['org_type' => 'Private company']));
        $this->postJson('/api/articles/'.Article::first()->id.'/download')->assertJsonPath('lead.status', 'not_qualified');

        $this->assertDatabaseMissing('salesforce_leads', ['external_key' => 's'.Article::first()->sponsorship->id.':nora@lakeside.example']);
    }

    public function test_real_looking_addresses_and_self_assigned_roles_are_refused(): void
    {
        $this->postJson('/api/register', $this->reader(['email' => 'nora@gmail.com']))->assertJsonValidationErrorFor('email');
        $this->postJson('/api/register', $this->reader(['role' => 'staff']))->assertJsonPath('user.role', 'reader');
    }

    public function test_unpublishing_in_the_cms_removes_the_paper_from_readers(): void
    {
        $article = Article::first();
        $this->postJson('/api/login/demo-staff');
        $this->putJson("/api/articles/{$article->id}", ['published' => false] + $article->only('title', 'summary', 'body'))->assertOk();
        $this->postJson('/api/logout');

        $this->assertNotContains($article->id, array_column($this->getJson('/api/articles')->json(), 'id'));
    }
}
