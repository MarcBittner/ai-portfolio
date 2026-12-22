<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

class PartnerKey
{
    public function handle(Request $request, Closure $next)
    {
        $partner = DB::table('partners')->where('api_key', (string) $request->header('X-Partner-Key'))->first();
        if ($partner === null) {
            return response()->json(['message' => 'Unknown or missing X-Partner-Key.'], 401);
        }
        $request->attributes->set('partner', $partner);

        return $next($request);
    }
}
