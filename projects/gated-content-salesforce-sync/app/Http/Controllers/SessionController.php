<?php

namespace App\Http\Controllers;

use App\Leads\Qualification;
use App\Models\User;
use App\Salesforce\SimulatedSalesforce;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Auth;
use Illuminate\Validation\Rule;
use Illuminate\Validation\ValidationException;

class SessionController
{
    public const DEMO_STAFF = 'adops@desk.example';

    public function show(Request $request)
    {
        return response()->json([
            'user' => $request->user(),
            'csrf' => csrf_token(),
            'options' => [
                'org_types' => Qualification::ORG_TYPES,
                'states' => SimulatedSalesforce::STATES,
                'job_functions' => SimulatedSalesforce::JOB_FUNCTIONS,
            ],
        ]);
    }

    public function register(Request $request)
    {
        // Public demo: only reserved .example addresses, so nobody's real address is ever stored or shown.
        $data = $request->validate([
            'first_name' => 'required|string|max:40',
            'last_name' => 'required|string|max:80',
            'email' => ['required', 'email', 'max:120', 'ends_with:.example', 'unique:users'],
            'password' => 'required|string|min:8|max:72',
            'organisation' => 'required|string|max:120',
            'org_type' => ['required', Rule::in(Qualification::ORG_TYPES)],
            'state' => ['required', Rule::in(SimulatedSalesforce::STATES)],
            'job_function' => ['required', Rule::in(SimulatedSalesforce::JOB_FUNCTIONS)],
        ], ['email.ends_with' => 'Use a made-up address ending in .example.']);

        Auth::login(User::create($data));
        $request->session()->regenerate();

        return $this->show($request);
    }

    public function login(Request $request)
    {
        $credentials = $request->validate(['email' => 'required|email', 'password' => 'required|string']);
        if (! Auth::attempt($credentials)) {
            throw ValidationException::withMessages(['email' => 'That email and password do not match.']);
        }
        $request->session()->regenerate();

        return $this->show($request);
    }

    public function demoStaff(Request $request)
    {
        Auth::login(User::where('email', self::DEMO_STAFF)->where('role', 'staff')->firstOrFail());
        $request->session()->regenerate();

        return $this->show($request);
    }

    public function logout(Request $request)
    {
        Auth::logout();
        $request->session()->invalidate();
        $request->session()->regenerateToken();

        return $this->show($request);
    }
}
