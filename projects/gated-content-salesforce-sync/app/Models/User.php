<?php

namespace App\Models;

use Illuminate\Foundation\Auth\User as Authenticatable;

class User extends Authenticatable
{
    protected $fillable = ['first_name', 'last_name', 'email', 'password', 'organisation', 'org_type', 'state', 'job_function'];

    protected $hidden = ['password', 'remember_token'];

    protected $attributes = ['role' => 'reader'];

    protected function casts(): array
    {
        return ['password' => 'hashed'];
    }

    public function isStaff(): bool
    {
        return $this->role === 'staff';
    }
}
