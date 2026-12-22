<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class Article extends Model
{
    protected $fillable = ['slug', 'title', 'summary', 'body', 'published'];

    protected function casts(): array
    {
        return ['published' => 'boolean'];
    }

    public function sponsorship()
    {
        return $this->hasOne(Sponsorship::class);
    }
}
