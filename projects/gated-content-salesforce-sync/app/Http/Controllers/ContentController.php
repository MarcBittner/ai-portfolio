<?php

namespace App\Http\Controllers;

use App\Leads\LeadSync;
use App\Leads\Qualification;
use App\Models\Article;
use App\Models\Lead;
use Illuminate\Http\Request;

class ContentController
{
    public function index(Request $request)
    {
        return Article::with('sponsorship')
            ->when(! $request->user()?->isStaff(), fn ($q) => $q->where('published', true))
            ->orderBy('id')
            ->get()
            ->map(fn (Article $a) => [
                'id' => $a->id, 'slug' => $a->slug, 'title' => $a->title, 'summary' => $a->summary,
                'published' => $a->published, 'sponsor' => $a->sponsorship?->sponsor,
                // The body is the gated part: it is only sent to a signed-in reader.
                'body' => $request->user() ? $a->body : null,
            ]);
    }

    public function download(Request $request, Article $article, LeadSync $sync)
    {
        abort_unless($article->published && $article->sponsorship, 404);
        $user = $request->user();
        abort_if($user->isStaff(), 409, 'Ad ops accounts do not count as leads. Sign out and register as a reader.');

        $lead = Lead::firstOrCreate(
            ['campaign_key' => "s{$article->sponsorship->id}:".strtolower($user->email)],
            [
                'sponsorship_id' => $article->sponsorship->id,
                'status' => Qualification::counts($user->org_type) ? Lead::PENDING : Lead::NOT_QUALIFIED,
            ] + $user->only('email', 'first_name', 'last_name', 'organisation', 'state', 'job_function'),
        );
        if ($lead->status === Lead::PENDING) {
            $sync->sync($lead);
        }

        return ['lead' => $lead->only('status', 'salesforce_id', 'error_code')];
    }

    public function update(Request $request, Article $article)
    {
        $article->update($request->validate([
            'title' => 'required|string|max:140',
            'summary' => 'required|string|max:300',
            'body' => 'required|string|max:4000',
            'published' => 'required|boolean',
        ]));

        return $article;
    }
}
