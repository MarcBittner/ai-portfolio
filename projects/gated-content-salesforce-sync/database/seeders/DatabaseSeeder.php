<?php

namespace Database\Seeders;

use App\Http\Controllers\SessionController;
use App\Leads\LeadSync;
use App\Models\Article;
use App\Models\Lead;
use App\Models\Sponsorship;
use App\Models\User;
use Carbon\CarbonImmutable;
use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;

/** Invented sponsors, readers and organisations. Running it again restores the starting state. */
class DatabaseSeeder extends Seeder
{
    private const PEOPLE = [['Dana', 'Ruiz'], ['Marcus', 'Bell'], ['Priya', 'Nair'], ['Tom', 'Okafor'], ['Lena', 'Vogt'], ['Sam', 'Whitaker'], ['Ana', 'Petrov'], ['Luis', 'Carrillo'], ['Joan', 'Metz'], ['Kofi', 'Mensah'], ['Ruth', 'Allard'], ['Ben', 'Sato'], ['Mia', 'Larsen'], ['Omar', 'Haddad']];

    private const PLACES = [['Riverbend County', 'CA'], ['City of Alder Falls', 'TX'], ['Cedar Ridge School District', 'OH'], ['State Department of Transit', 'WA'], ['Harbor Point Police', 'FL'], ['Summit Valley College', 'CO'], ['Prairie Township', 'IL']];

    private const OLDEST_START = -24;

    public function run(): void
    {
        DB::transaction(function () {
            foreach (['salesforce_leads', 'leads', 'sponsorships', 'articles'] as $table) {
                DB::table($table)->delete();
            }
            DB::table('users')->where('role', '!=', 'staff')->delete();
            $this->seed(app(LeadSync::class), CarbonImmutable::today());
        });
    }

    /** The sample campaigns are dated relative to today, so a long-running demo rebuilds them each new day. */
    public function refreshIfStale(): void
    {
        $oldest = Sponsorship::min('starts_on');
        if ($oldest === null || substr($oldest, 0, 10) !== CarbonImmutable::today()->addDays(self::OLDEST_START)->toDateString()) {
            $this->run();
        }
    }

    private function seed(LeadSync $sync, CarbonImmutable $today): void
    {
        if (! User::where('email', SessionController::DEMO_STAFF)->exists()) {
            (new User)->forceFill([
                'first_name' => 'Ad', 'last_name' => 'Ops', 'email' => SessionController::DEMO_STAFF, 'password' => Str::random(40), 'role' => 'staff',
                'organisation' => 'Publisher', 'org_type' => 'Private company', 'state' => 'CA', 'job_function' => 'IT',
            ])->save();
        }

        $campaigns = [
            ['zero-trust-county-networks', 'Zero trust for county networks', 'Northwind Security', 'A field guide for county IT teams moving off flat networks.', 40, self::OLDEST_START, 6, 26, 6],
            ['permitting-backlog-playbook', 'Clearing the permitting backlog', 'Brightpath Software', 'How three cities cut permit review time without adding staff.', 20, -15, 15, 11, 0],
            ['k12-ransomware-recovery', 'Ransomware recovery for school districts', 'Granite Backup', 'What to restore first, and how to prove the backups work.', 25, -20, 10, 7, 1],
        ];
        $n = 0;
        foreach ($campaigns as [$slug, $title, $sponsor, $summary, $goal, $from, $to, $good, $bad]) {
            $article = Article::create([
                'slug' => $slug, 'title' => $title, 'summary' => $summary, 'published' => true,
                'body' => "$summary\n\n1. Take an inventory before buying anything.\n2. Pick one service and finish it.\n3. Write down who decides when it goes wrong.\n\nThis paper is invented sample content for the demo.",
            ]);
            $campaign = Sponsorship::create([
                'article_id' => $article->id, 'sponsor' => $sponsor, 'lead_goal' => $goal,
                'starts_on' => $today->addDays($from)->toDateString(), 'ends_on' => $today->addDays($to)->toDateString(),
            ]);
            for ($i = 0; $i < $good + $bad; $i++, $n++) {
                $sync->sync($this->lead($campaign->id, $n, $i < $good ? null : $i - $good));
            }
        }
    }

    private function lead(int $campaign, int $n, ?int $fault): Lead
    {
        [$first, $last] = self::PEOPLE[$n % count(self::PEOPLE)];
        [$org, $state] = self::PLACES[$n % count(self::PLACES)];
        $email = strtolower("$first.$last$n@".Str::slug($org).'.example');
        $data = [
            'sponsorship_id' => $campaign, 'campaign_key' => "s$campaign:$email", 'email' => $email,
            'first_name' => $first, 'last_name' => $last, 'organisation' => $org, 'state' => $state,
            'job_function' => ['IT', 'Finance', 'Procurement', 'Public Safety', 'Education'][$n % 5],
        ];
        // The faults an old form or an imported list produces.
        if ($fault !== null) {
            $data = array_merge($data, [
                ['state' => 'California'], ['organisation' => ''], ['job_function' => 'Information Tech'],
                ['state' => 'Texas'], ['organisation' => ''], ['last_name' => ''],
            ][$fault % 6]);
        }

        return Lead::create($data);
    }
}
