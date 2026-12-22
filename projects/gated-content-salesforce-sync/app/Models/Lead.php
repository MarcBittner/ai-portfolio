<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class Lead extends Model
{
    public const PENDING = 'pending';

    public const SYNCED = 'synced';

    public const FAILED = 'failed';

    public const NOT_QUALIFIED = 'not_qualified';

    protected $guarded = [];

    protected $attributes = ['attempts' => 0, 'status' => self::PENDING];
}
