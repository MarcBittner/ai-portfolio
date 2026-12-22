<?php

namespace App\Services;

use Illuminate\Support\Facades\DB;

class Seeder
{
    public function run(int $history): void
    {
        DB::transaction(function () use ($history) {
            DB::unprepared(file_get_contents(database_path('schema.sql')));

            DB::table('partners')->insert([
                ['name' => 'Northwind Skin', 'api_key' => 'demo-skin'],
                ['name' => 'Harbor Weight Care', 'api_key' => 'demo-weight'],
            ]);
            DB::insert("INSERT INTO clinicians (name, licensed_states) VALUES
                ('Dr. Rivera', '{CA,TX,NY}'), ('Dr. Okafor', '{FL,GA,NY}')");
            DB::table('settings')->insert(['key' => 'pharmacy_mode', 'value' => 'ok']);

            DB::insert("INSERT INTO cases (partner_id, external_ref, patient_ref, state, category, medication, status, received_at)
                SELECT 1 + n % 2, 'hist-' || n, 'pt-' || (10000 + n),
                       (ARRAY['CA','TX','NY','FL','GA'])[1 + n % 5],
                       (ARRAY['Dermatology','Weight management','Hair loss','Thyroid','Men''s health'])[1 + n % 5],
                       (ARRAY['Tretinoin 0.025% cream','Semaglutide 0.25 mg','Finasteride 1 mg','Levothyroxine 50 mcg','Sildenafil 50 mg'])[1 + n % 5],
                       'completed', now() - interval '2 days' - make_interval(mins => n)
                FROM generate_series(1, ?::int) n", [$history]);

            DB::insert("INSERT INTO cases (partner_id, external_ref, patient_ref, state, category, medication, status, received_at) VALUES
                (1, 'NS-4411', 'pt-2041', 'CA', 'Dermatology', 'Tretinoin 0.025% cream', 'waiting_review', now() - interval '47 minutes'),
                (2, 'HW-9027', 'pt-2042', 'FL', 'Weight management', 'Semaglutide 0.25 mg', 'waiting_review', now() - interval '31 minutes'),
                (1, 'NS-4412', 'pt-2043', 'TX', 'Hair loss', 'Finasteride 1 mg', 'waiting_review', now() - interval '18 minutes'),
                (2, 'HW-9028', 'pt-2044', 'NY', 'Thyroid', 'Levothyroxine 50 mcg', 'waiting_review', now() - interval '9 minutes')");
        });
        DB::statement('ANALYZE cases');
    }
}
