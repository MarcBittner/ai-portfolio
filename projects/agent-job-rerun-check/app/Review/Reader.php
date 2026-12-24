<?php

namespace App\Review;

use Illuminate\Support\Str;
use PhpParser\Error;
use PhpParser\Node;
use PhpParser\Node\Expr;
use PhpParser\Node\Stmt;
use PhpParser\NodeFinder;
use PhpParser\ParserFactory;
use PhpParser\PrettyPrinter\Standard;

/**
 * Turns the handle() method of a job into a small tree of steps the simulator can walk.
 * The code is parsed, never run.
 *
 * Nodes: ['op', array] | ['if', pred, then, else] | ['try', body, catch] | ['tx', body] | ['fn', body]
 *        | ['loop', guards, body, meta] | ['exit', 'return'|'item'|'throw'] | ['need', opId]
 * Predicates: ['eq', field, value] | ['set', field] | ['exists', table] | ['claimed', opId] | ['ok', opId]
 *        | ['not', p] | ['and', p, q] | ['or', p, q] | ['?', text]
 */
final class Reader
{
    private const READS = ['get', 'all', 'first', 'firstorfail', 'find', 'findorfail', 'findmany', 'count', 'exists', 'doesntexist', 'cursor',
        'pluck', 'value', 'sum', 'max', 'min', 'paginate', 'sole', 'lazy', 'lazybyid', 'firstwhere', 'each', 'eachbyid', 'chunk', 'chunkbyid'];

    private const KEYED = ['firstorcreate', 'updateorcreate', 'createorfirst', 'insertorignore', 'upsert', 'updateorinsert'];

    private const INSERTS = ['create', 'insert', 'insertgetid', 'forcecreate', 'increment', 'decrement', 'createmany'];

    private const PAGED = ['chunk', 'chunkbyid', 'each', 'eachbyid'];

    private const RANDOM = '/uuid|ulid|random|\brand\b|mt_rand|uniqid|now\(|time\(|Carbon|Date::/i';

    private const QUIET = ['Log', 'Cache', 'Str', 'Arr', 'Storage', 'Carbon', 'Config', 'Event', 'Number', 'Gate', 'Redis', 'Validator', 'CarbonImmutable'];

    /** Larger than any job one person would review in one go. It also bounds the work of the simulator. */
    private const MAX_STEPS = 60;

    /** What reaches the outside when it is called on an object or a class whose code is not here. */
    private const ACTS = '/^(create|place|charge|refund|send|capture|post|submit|pay|transfer|order|book|cancel|publish|push|void|fulfil+)/i';

    private Standard $printer;

    private int $nextOp = 1;

    /** @var array<string, string> variable => model class */
    private array $models = [];

    /** @var array<string, array> variable => where the collection came from */
    private array $sources = [];

    /** @var array<string, int> */
    private array $responses = [];

    /** @var array<string, int> */
    private array $claims = [];

    /** @var array<string, array<string, string>> values set on a model but not saved yet */
    private array $pending = [];

    /** @var array<string, true> */
    private array $random = [];

    /** @var array<string, true> relations loaded ahead */
    private array $loaded = [];

    /** @var array<string, string> parameter or property => type */
    private array $types = [];

    private int $depth = 0;

    private int $inlined = 0;

    private int $followed = 0;

    private int $nested = 0;

    /** @var list<int> lines that became a step */
    private array $readLines = [];

    /** @var array<string, Stmt\ClassMethod> handle() and the methods it calls */
    private array $methods = [];

    /** @var array<string, true> variables that hold a plain list */
    private array $lists = [];

    /** @var array<string, string> variable => model made with new and not saved yet */
    private array $fresh = [];

    /** @var array<int, string> */
    public array $notRead = [];

    private function __construct(private Stmt\Class_ $class)
    {
        $this->printer = new Standard;
    }

    /** @return list<array> one entry per class that has a handle() method */
    public static function jobs(string $code): array
    {
        if (! str_contains($code, '<?php')) {
            $code = '<?php '.$code; // on the same line, so that line numbers stay those of the pasted text
        }
        try {
            $tree = (new ParserFactory)->createForHostVersion()->parse($code) ?? [];
        } catch (Error $e) {
            throw new Unreadable('This is not readable as PHP. Line '.$e->getStartLine().': '.lcfirst($e->getRawMessage()).'.');
        }
        $deep = 0;
        foreach (\PhpToken::tokenize($code) as $t) {
            $deep += match ($t->text) {
                '{', '${' => 1, '}' => -1, default => 0,
            };
            if ($deep > 50) {
                throw new Unreadable('Line '.$t->line.' is more than 50 blocks deep. Paste one job at a time.');
            }
        }
        $out = [];
        foreach ((new NodeFinder)->findInstanceOf($tree, Stmt\Class_::class) as $class) {
            if ($class->getMethod('handle')?->stmts !== null && $class->getMethod('handle')) {
                $out[] = (new self($class))->job();
            }
        }
        if (! $out) {
            throw new Unreadable('No class with a handle() method was found. Paste the whole job class.');
        }

        return $out;
    }

    private function job(): array
    {
        $handle = $this->class->getMethod('handle');
        $defaults = [];
        foreach ($this->class->getProperties() as $group) {
            foreach ($group->props as $p) {
                if ($p->default instanceof Node\Scalar\Int_) {
                    $defaults[$p->name->toString()] = $p->default->value;
                }
                $this->types[$p->name->toString()] = $this->typeName($group->type);
            }
        }
        foreach ([$this->class->getMethod('__construct'), $handle] as $method) {
            foreach ($method?->params ?? [] as $p) {
                $this->param($p);
            }
        }
        $text = $this->printer->prettyPrint([$this->class]);
        $this->methods['handle'] = $handle;
        $tree = $this->block($handle->stmts);
        $this->nameWhatWasMissed();

        return [
            'name' => $this->class->name?->toString() ?? 'anonymous class',
            'line' => $handle->getStartLine(),
            'tries' => $defaults['tries'] ?? null,
            'timeout' => $defaults['timeout'] ?? null,
            'exclusive' => (bool) preg_match('/implements [^{]*ShouldBeUnique|new WithoutOverlapping|Cache::lock\(/', $text),
            'tree' => $tree,
            'not_read' => array_values(array_unique($this->notRead)),
        ];
    }

    /** No outside effect may be dropped without a word: a call that became no step is named as not judged. */
    private function nameWhatWasMissed(): void
    {
        $seen = [...$this->readLines, ...array_map(fn ($t) => (int) Str::after($t, 'line '), $this->notRead)];
        foreach ((new NodeFinder)->find(array_values($this->methods), fn (Node $n) => $n instanceof Expr\MethodCall || $n instanceof Expr\NullsafeMethodCall || $n instanceof Expr\StaticCall) as $n) {
            if (! $n->name instanceof Node\Identifier) {
                continue;
            }
            [$root] = $this->chain($n);
            $name = strtolower($n->name->toString());
            $class = $root instanceof Node\Name ? $root->getLast() : null;
            $acts = match (true) {
                $class === 'Http' => in_array($name, ['post', 'put', 'patch', 'delete', 'send'], true),
                $class === 'Mail', $class === 'Notification' => in_array($name, ['send', 'queue', 'later', 'sendnow', 'raw', 'notify'], true),
                $class !== null && in_array($class, self::QUIET, true) => false,
                $root instanceof Expr\Variable && ($root->name === 'this' || isset($this->lists[$root->name])) => false,
                default => in_array($name, [...self::KEYED, ...self::INSERTS, 'update', 'save', 'dispatch', 'dispatchsync', 'notify'], true),
            };
            if ($acts && ! array_filter($seen, fn ($l) => $l >= $n->getStartLine() && $l <= $n->getEndLine())) {
                $this->unread($n->name, Str::limit($class ? "$class::{$n->name}()" : $this->text($root)."->{$n->name}()", 60));
            }
        }
    }

    private function typeName(?Node $type): string
    {
        return $type instanceof Node\Name ? $type->getLast() : ($type instanceof Node\NullableType ? $this->typeName($type->type) : '');
    }

    private function param(Node\Param $p): void
    {
        $name = $p->var->name;
        $type = $this->typeName($p->type);
        $this->types[$name] = $type;
        if ($type && ! preg_match('/(Service|Client|Gateway|Api|Repository|Action|Interface|Collection|Request)$/', $type)) {
            $this->models[$name] ??= $type;
        }
    }

    /** @param Node[] $stmts */
    private function block(array $stmts): array
    {
        $out = [];
        while ($s = array_shift($stmts)) {
            if ($s instanceof Stmt\Expression && $this->isDb($s->expr, 'beginTransaction')) {
                $inner = [];
                while ($stmts && ! ($stmts[0] instanceof Stmt\Expression && $this->isDb($stmts[0]->expr, 'commit'))) {
                    $inner[] = array_shift($stmts);
                }
                $end = array_shift($stmts);
                $out[] = ['tx', $this->block($inner), $this->commit($end?->getStartLine() ?? $s->getEndLine())];

                continue;
            }
            array_push($out, ...$this->statement($s));
        }

        return $out;
    }

    private function isDb(Node $e, string $method): bool
    {
        return $e instanceof Expr\StaticCall && $e->class instanceof Node\Name && $e->class->getLast() === 'DB'
            && $e->name instanceof Node\Identifier && $e->name->toString() === $method;
    }

    private function commit(int $line): array
    {
        return ['op', ['id' => $this->nextOp++, 'kind' => 'commit', 'line' => $line, 'label' => 'commit']];
    }

    private function statement(Node $s): array
    {
        return match (true) {
            $s instanceof Stmt\Expression => $this->expr($s->expr),
            $s instanceof Stmt\Return_ => [...($s->expr ? $this->expr($s->expr) : []), ['exit', 'return']],
            $s instanceof Stmt\Continue_, $s instanceof Stmt\Break_ => [['exit', 'item']],
            $s instanceof Stmt\If_ => $this->condition($s),
            $s instanceof Stmt\Foreach_ => $this->loop($s),
            $s instanceof Stmt\TryCatch => $this->tryCatch($s),
            $s instanceof Stmt\For_, $s instanceof Stmt\While_, $s instanceof Stmt\Do_ => [['loop', [], $this->deeper($s->stmts), ['inner' => true, 'line' => $s->getStartLine()]]],
            $s instanceof Stmt\Switch_ => $this->unread($s, 'switch'),
            $s instanceof Stmt\Block => $this->block($s->stmts),
            $s instanceof Stmt\Echo_, $s instanceof Stmt\Nop, $s instanceof Stmt\Unset_ => [],
            default => [],
        };
    }

    private function unread(Node $n, string $what): array
    {
        $this->notRead[] = "line {$n->getStartLine()}: $what";

        return [];
    }

    private function deeper(array $stmts): array
    {
        $this->depth++;
        $out = $this->block($stmts);
        $this->depth--;

        return $out;
    }

    private function tryCatch(Stmt\TryCatch $s): array
    {
        $body = $this->block($s->stmts);
        $catch = $s->catches ? $this->block($s->catches[0]->stmts) : [['exit', 'throw']];

        return [['try', $body, $catch], ...($s->finally ? $this->block($s->finally->stmts) : [])];
    }

    private function condition(Stmt\If_ $s): array
    {
        if (++$this->nested > 200) {
            throw new Unreadable('This class has more than 200 conditions. Paste one job at a time.');
        }
        [$before, $pred] = $this->predicate($s->cond);
        $then = $this->block($s->stmts);
        $else = [];
        if ($s->elseifs) {
            $first = $s->elseifs[0];
            $else = $this->condition(new Stmt\If_($first->cond, ['stmts' => $first->stmts, 'elseifs' => array_slice($s->elseifs, 1), 'else' => $s->else], $first->getAttributes()));
        } elseif ($s->else) {
            $else = $this->block($s->else->stmts);
        }

        return [...$before, ['if', $pred, $then, $else]];
    }

    private function text(Node $n): string
    {
        return $this->printer->prettyPrint([$n]);
    }

    /** @return array{array, array} steps that run while asking, and the predicate */
    private function predicate(Expr $e): array
    {
        if ($e instanceof Expr\BooleanNot) {
            [$b, $p] = $this->predicate($e->expr);

            return [$b, ['not', $p]];
        }
        if ($e instanceof Expr\BinaryOp\BooleanAnd || $e instanceof Expr\BinaryOp\BooleanOr) {
            [$b1, $p] = $this->predicate($e->left);
            [$b2, $q] = $this->predicate($e->right);

            return [[...$b1, ...$b2], [$e instanceof Expr\BinaryOp\BooleanAnd ? 'and' : 'or', $p, $q]];
        }
        if ($e instanceof Expr\Assign) {
            $steps = $this->expr($e);

            return [$steps, $this->predicate($e->var)[1]];
        }
        if ($e instanceof Expr\Variable && is_string($e->name)) {
            return [[], isset($this->claims[$e->name]) ? ['claimed', $this->claims[$e->name]] : ['?', '$'.$e->name]];
        }
        if ($e instanceof Expr\BinaryOp) {
            return $this->comparison($e);
        }
        if ($field = $this->field($e)) {
            return [[], ['set', $field]];
        }
        if ($e instanceof Expr\Isset_) {
            $field = $this->field($e->vars[0]);

            return [[], $field ? ['set', $field] : ['?', $this->text($e)]];
        }
        if ($e instanceof Expr\Empty_ || ($e instanceof Expr\FuncCall && $e->name instanceof Node\Name && in_array($e->name->toString(), ['is_null', 'blank'], true))) {
            $field = $this->field($e instanceof Expr\Empty_ ? $e->expr : $e->getArgs()[0]->value);

            return [[], $field ? ['not', ['set', $field]] : ['?', $this->text($e)]];
        }
        [$root, $calls] = $this->chain($e);
        $last = $calls ? strtolower(end($calls)['name']) : '';
        if ($root instanceof Expr\Variable && isset($this->responses[$root->name])) {
            $ok = ['ok', $this->responses[$root->name]];

            return match ($last) {
                'successful', 'ok', 'created', 'accepted' => [[], $ok],
                'failed', 'clienterror', 'servererror' => [[], ['not', $ok]],
                default => [[], ['?', $this->text($e)]],
            };
        }
        $steps = $this->expr($e);
        $op = $steps ? end($steps) : null;
        if ($op && $op[0] === 'op') {
            if ($op[1]['kind'] === 'http' && in_array($last, ['successful', 'ok', 'created', 'accepted', 'failed', 'clienterror', 'servererror'], true)) {
                $ok = ['ok', $op[1]['id']];

                return [$steps, in_array($last, ['failed', 'clienterror', 'servererror'], true) ? ['not', $ok] : $ok];
            }
            if ($op[1]['kind'] === 'write' && $op[1]['claim']) {
                return [$steps, ['claimed', $op[1]['id']]];
            }
            if ($op[1]['kind'] === 'read' && in_array($last, ['exists', 'doesntexist'], true)) {
                $p = ['exists', $op[1]['table']];

                return [$steps, $last === 'exists' ? $p : ['not', $p]];
            }
        }

        return [$steps, ['?', $this->text($e)]];
    }

    private function comparison(Expr\BinaryOp $e): array
    {
        $unknown = [[], ['?', $this->text($e)]];
        [$left, $right] = [$e->left, $e->right];
        $equal = $e instanceof Expr\BinaryOp\Identical || $e instanceof Expr\BinaryOp\Equal;
        $unequal = $e instanceof Expr\BinaryOp\NotIdentical || $e instanceof Expr\BinaryOp\NotEqual;
        if ($left instanceof Expr\Variable && isset($this->claims[$left->name]) && $right instanceof Node\Scalar\Int_) {
            $p = ['claimed', $this->claims[$left->name]];
            $none = ($equal && $right->value === 0) || ($unequal && $right->value === 1) || ($e instanceof Expr\BinaryOp\Smaller && $right->value === 1);

            return [[], $none ? ['not', $p] : $p];
        }
        if (! $equal && ! $unequal) {
            return $unknown;
        }
        if (! $this->field($left)) {
            [$left, $right] = [$right, $left];
        }
        $field = $this->field($left);
        if (! $field) {
            return $unknown;
        }
        $value = $this->text($right);
        $p = strtolower($value) === 'null' ? ['not', ['set', $field]] : ['eq', $field, $value];

        return [[], $unequal ? ['not', $p] : $p];
    }

    /** "Order.status" for $order->status when $order is known to be an Order. */
    private function field(Expr $e): ?string
    {
        if (($e instanceof Expr\PropertyFetch || $e instanceof Expr\NullsafePropertyFetch) && $e->name instanceof Node\Identifier
            && ($model = $this->modelOf($e->var))) {
            return $this->tableOf($model).'.'.$e->name->toString();
        }

        return null;
    }

    private function modelOf(Expr $e): ?string
    {
        if ($e instanceof Expr\Variable && is_string($e->name)) {
            return $this->models[$e->name] ?? null;
        }
        if ($e instanceof Expr\PropertyFetch && $e->var instanceof Expr\Variable && $e->var->name === 'this' && $e->name instanceof Node\Identifier) {
            return $this->models[$e->name->toString()] ?? null;
        }

        return null;
    }

    private function tableOf(string $model): string
    {
        return Str::snake(Str::pluralStudly($model));
    }

    /** @return array{Node, list<array{name: string, args: array, line: int}>} the start of a call chain, and its calls in order */
    private function chain(Expr $e): array
    {
        $calls = [];
        while ($e instanceof Expr\MethodCall || $e instanceof Expr\NullsafeMethodCall) {
            $calls[] = ['name' => $e->name instanceof Node\Identifier ? $e->name->toString() : '?', 'args' => $e->isFirstClassCallable() ? [] : $e->getArgs(), 'line' => $e->name->getStartLine()];
            $e = $e->var;
        }
        if ($e instanceof Expr\StaticCall && $e->class instanceof Node\Name) {
            $calls[] = ['name' => $e->name instanceof Node\Identifier ? $e->name->toString() : '?', 'args' => $e->isFirstClassCallable() ? [] : $e->getArgs(), 'line' => $e->name->getStartLine()];

            return [$e->class, array_reverse($calls)];
        }

        return [$e, array_reverse($calls)];
    }

    private function op(string $kind, int $line, string $label, array $more = []): array
    {
        if ($this->nextOp > self::MAX_STEPS) {
            throw new Unreadable('This job has more than '.self::MAX_STEPS.' steps. Paste one job at a time.');
        }
        $this->readLines[] = $line;

        return ['op', ['id' => $this->nextOp++, 'kind' => $kind, 'line' => $line, 'label' => $label] + $more];
    }

    private function expr(Expr $e): array
    {
        if ($e instanceof Expr\Assign) {
            return $this->assign($e);
        }
        if ($e instanceof Expr\Throw_) {
            return [['exit', 'throw']];
        }
        if ($e instanceof Expr\Match_) {
            return $this->unread($e, 'match');
        }
        if ($e instanceof Expr\FuncCall && $e->name instanceof Node\Name) {
            return $this->func($e);
        }
        if ($e instanceof Expr\MethodCall || $e instanceof Expr\NullsafeMethodCall || $e instanceof Expr\StaticCall) {
            return $this->call($e);
        }
        if ($e instanceof Expr\Ternary) {
            [$before, $pred] = $this->predicate($e->cond);

            return [...$before, ['if', $pred, $e->if ? $this->expr($e->if) : [], $this->expr($e->else)]];
        }
        if ($e instanceof Expr\BinaryOp\Coalesce) {
            return [...$this->expr($e->left), ...(($right = $this->expr($e->right)) ? [['if', ['?', $this->text($e->left).' is null'], $right, []]] : [])];
        }
        if ($e instanceof Expr\ErrorSuppress || $e instanceof Expr\Cast || $e instanceof Expr\BooleanNot) {
            return $this->expr($e->expr);
        }
        if ($e instanceof Expr\Array_) {
            return array_merge([], ...array_map(fn ($i) => $i ? $this->expr($i->value) : [], $e->items));
        }

        return $this->reads($e);
    }

    /** Relations that are fetched one by one because nothing loaded them ahead. */
    private function reads(Node $n): array
    {
        $out = [];
        foreach ((new NodeFinder)->find([$n], fn (Node $x) => $x instanceof Expr\PropertyFetch || $x instanceof Expr\NullsafePropertyFetch || $x instanceof Expr\MethodCall) as $x) {
            $rel = $x->var;
            if ($rel instanceof Expr\PropertyFetch && $rel->name instanceof Node\Identifier && $this->modelOf($rel->var)) {
                array_push($out, ...$this->relation($rel));
            }
        }

        return $out;
    }

    private function relation(Expr\PropertyFetch $rel): array
    {
        $name = $rel->name->toString();
        // $order->created_at->format() is a cast column, not another table.
        if (isset($this->loaded[$name]) || preg_match('/_(at|on|date|cents)$|^(status|type|state|pivot)$/', $name)) {
            return [];
        }
        $this->loaded[$name] = true;

        return [$this->op('read', $rel->getStartLine(), "$name of each row", ['table' => $this->tableOf(Str::studly(Str::singular($name))), 'where' => ['id'], 'relation' => $name])];
    }

    private function assign(Expr\Assign $e): array
    {
        $var = $e->var;
        if (($var instanceof Expr\PropertyFetch) && $var->name instanceof Node\Identifier && ($model = $this->modelOf($var->var))) {
            $this->pending[$this->tableOf($model)][$var->name->toString()] = $this->text($e->expr);

            return $this->expr($e->expr);
        }
        $steps = $this->expr($e->expr);
        if (! $var instanceof Expr\Variable || ! is_string($var->name)) {
            return $steps;
        }
        $name = $var->name;
        unset($this->responses[$name], $this->claims[$name], $this->models[$name], $this->sources[$name], $this->random[$name], $this->lists[$name], $this->fresh[$name]);
        if ($e->expr instanceof Expr\Array_ || ($e->expr instanceof Expr\FuncCall && $e->expr->name instanceof Node\Name && $e->expr->name->toString() === 'collect')
            || ($e->expr instanceof Expr\New_ && $e->expr->class instanceof Node\Name && $e->expr->class->getLast() === 'Collection')) {
            $this->lists[$name] = true;
        }
        if (preg_match(self::RANDOM, $this->text($e->expr)) || $this->usesRandom($e->expr)) {
            $this->random[$name] = true;
        }
        $op = $steps ? end($steps) : null;
        if ($op && $op[0] === 'op') {
            $o = $op[1];
            if ($o['kind'] === 'http') {
                $this->responses[$name] = $o['id'];
            } elseif ($o['kind'] === 'write') {
                $this->claims[$name] = $o['id'];
            }
            if (! empty($o['model'])) {
                $this->models[$name] = $o['model'];
            }
        }
        [$root, $calls] = $this->chain($e->expr);
        if (! isset($this->models[$name]) && ($source = $this->source($root, $calls))) {
            $this->sources[$name] = $source;
        }
        if ($e->expr instanceof Expr\New_ && $e->expr->class instanceof Node\Name) {
            $this->models[$name] = $this->fresh[$name] = $e->expr->class->getLast();
            $table = $this->tableOf($this->models[$name]);
            $first = ($e->expr->args[0] ?? null)?->value;
            $this->pending[$table] = $this->sets($first);
        }

        return $steps;
    }

    private function usesRandom(Node $n): bool
    {
        return (bool) (new NodeFinder)->findFirst([$n], fn (Node $x) => $x instanceof Expr\Variable && is_string($x->name) && isset($this->random[$x->name]));
    }

    /** Where a list of models comes from: its table, its filters, how it is paged. */
    private function source(Node $root, array $calls): ?array
    {
        if ($root instanceof Expr\Variable && is_string($root->name) && isset($this->sources[$root->name])) {
            return $this->sources[$root->name];
        }
        if (! $root instanceof Node\Name || in_array($root->getLast(), [...self::QUIET, 'Http', 'Mail', 'Notification', 'Bus'], true)) {
            return null;
        }
        [$table, $model] = $this->start($root, $calls);
        if (! $table) {
            return null;
        }
        $source = ['table' => $table, 'model' => $model, 'guards' => $this->filters($table, $calls), 'where' => $this->columns($calls),
            'with' => 0, 'limit' => null, 'paged' => null, 'page' => null, 'all' => false, 'line' => $calls[0]['line']];
        foreach ($calls as $c) {
            $name = strtolower($c['name']);
            $int = ($c['args'][0] ?? null)?->value instanceof Node\Scalar\Int_ ? $c['args'][0]->value->value : null;
            if (in_array($name, ['limit', 'take'], true)) {
                $source['limit'] = $int;
            }
            if (in_array($name, self::PAGED, true) || in_array($name, ['lazy', 'lazybyid', 'cursor'], true)) {
                $source['paged'] ??= $name;
                $source['page'] ??= $int ?? 1000;
            }
            if (in_array($name, ['get', 'all'], true)) {
                $source['all'] = true;
            }
            if ($name === 'with') {
                $source['with'] += $this->remember($c['args']);
            }
        }

        return $source;
    }

    /** @return int how many relations, one query each */
    private function remember(array $args): int
    {
        $relations = [];
        foreach ((new NodeFinder)->findInstanceOf($args, Node\Scalar\String_::class) as $s) {
            foreach (explode('.', $s->value) as $part) {
                $this->loaded[Str::before($part, ':')] = $relations[Str::before($part, ':')] = true;
            }
        }

        return count($relations);
    }

    /** @return array{?string, ?string} table and model of a query */
    private function start(Node\Name $root, array $calls): array
    {
        if ($root->getLast() === 'DB') {
            $t = strtolower($calls[0]['name']) === 'table' ? ($calls[0]['args'][0] ?? null)?->value : null;

            return $t instanceof Node\Scalar\String_ ? [$t->value, null] : [null, null];
        }

        return [$this->tableOf($root->getLast()), $root->getLast()];
    }

    private function filters(string $table, array $calls): array
    {
        $out = [];
        foreach ($calls as $c) {
            $name = strtolower($c['name']);
            $col = ($c['args'][0] ?? null)?->value;
            if (! $col instanceof Node\Scalar\String_) {
                continue;
            }
            $field = $table.'.'.$col->value;
            if ($name === 'where' && count($c['args']) === 2) {
                $out[] = ['eq', $field, $this->text($c['args'][1]->value)];
            } elseif ($name === 'where' && count($c['args']) === 3 && $c['args'][1]->value instanceof Node\Scalar\String_) {
                $value = $this->text($c['args'][2]->value);
                $out[] = match ($c['args'][1]->value->value) {
                    '=' => ['eq', $field, $value],
                    '!=', '<>' => ['not', ['eq', $field, $value]],
                    default => ['?', $field],
                };
            } elseif ($name === 'wherenull') {
                $out[] = ['not', ['set', $field]];
            } elseif ($name === 'wherenotnull') {
                $out[] = ['set', $field];
            }
        }

        return $out;
    }

    private function columns(array $calls): array
    {
        $out = [];
        foreach ($calls as $c) {
            $name = strtolower($c['name']);
            if (in_array($name, ['find', 'findorfail', 'findmany', 'wherekey'], true)) {
                $out[] = 'id';
            }
            if (str_starts_with($name, 'where') || $name === 'firstwhere') {
                $a = ($c['args'][0] ?? null)?->value;
                if ($a instanceof Node\Scalar\String_) {
                    $out[] = Str::afterLast($a->value, '.');
                }
            }
        }

        return $out;
    }

    private function loop(Stmt\Foreach_ $s): array
    {
        [$root, $calls] = $this->chain($s->expr);
        $source = $this->source($root, $calls);
        $before = $s->expr instanceof Expr\Variable ? [] : $this->expr($s->expr);
        $inner = $this->depth > 0 && ! ($s->expr instanceof Expr\Variable && $source);
        if ($s->valueVar instanceof Expr\Variable && is_string($s->valueVar->name)) {
            $model = $source['model'] ?? null;
            if (! $source && $s->expr instanceof Expr\PropertyFetch && $s->expr->name instanceof Node\Identifier && $this->modelOf($s->expr->var)) {
                $before = $this->relation($s->expr);
                $model = Str::studly(Str::singular($s->expr->name->toString()));
            }
            unset($this->models[$s->valueVar->name]);
            if ($model) {
                $this->models[$s->valueVar->name] = $model;
            }
        }

        return [...$before, ['loop', $source['guards'] ?? [], $this->deeper($s->stmts), ['inner' => $inner, 'line' => $s->getStartLine(), 'source' => $source]]];
    }

    private function func(Expr\FuncCall $e): array
    {
        $name = $e->name->toString();
        $args = $e->isFirstClassCallable() ? [] : $e->getArgs();
        $first = ($args[0] ?? null)?->value;
        if (in_array($name, ['dispatch', 'dispatch_sync', 'event', 'broadcast'], true) && $first instanceof Expr\New_ && $first->class instanceof Node\Name) {
            return [$this->op('dispatch', $e->getStartLine(), $first->class->getLast().' queued', ['target' => $first->class->getLast(), 'after' => false])];
        }
        if (in_array($name, ['throw_if', 'throw_unless', 'abort_if'], true)) {
            [$b, $p] = $this->predicate($first);

            return [...$b, ['if', $name === 'throw_unless' ? ['not', $p] : $p, [['exit', 'throw']], []]];
        }
        if ($name === 'retry' && isset($args[1]) && ($args[1]->value instanceof Expr\Closure || $args[1]->value instanceof Expr\ArrowFunction)) {
            return [['fn', $this->closure($args[1]->value)]];
        }

        return $this->reads($e);
    }

    private function closure(Expr $f, ?array $source = null, bool $collection = false): array
    {
        if ($f instanceof Expr\ArrowFunction) {
            $stmts = [new Stmt\Expression($f->expr, $f->expr->getAttributes())];
        } elseif ($f instanceof Expr\Closure) {
            $stmts = $f->stmts;
        } else {
            return $this->unread($f, 'a function passed by name');
        }
        if ($source && isset($f->params[0]) && is_string($f->params[0]->var->name)) {
            $name = $f->params[0]->var->name;
            if ($collection) {
                $this->sources[$name] = $source;
            } elseif ($source['model']) {
                $this->models[$name] = $source['model'];
            }
        }

        return $collection ? $this->block($stmts) : $this->deeper($stmts);
    }

    private function call(Expr $e): array
    {
        [$root, $calls] = $this->chain($e);
        $line = $calls[0]['line'];
        $names = array_map(fn ($c) => strtolower($c['name']), $calls);
        if ($root instanceof Node\Name) {
            $class = $root->getLast();
            if ($class === 'Http') {
                return $this->http($calls, $names);
            }
            if ($class === 'DB' && $names[0] === 'transaction') {
                $f = ($calls[0]['args'][0] ?? null)?->value;

                return $f ? [['tx', [['fn', $this->closure($f)]], $this->commit($e->getEndLine())]] : [];
            }
            if ($class === 'DB' && $names[0] !== 'table') {
                return in_array($names[0], ['aftercommit', 'raw', 'rollback'], true) ? [] : $this->unread($e, "DB::{$calls[0]['name']}()");
            }
            if ($class === 'Mail' || $class === 'Notification') {
                return $this->mail($calls, $names, $line);
            }
            if (in_array($names[0], ['dispatch', 'dispatchif', 'dispatchsync', 'dispatchunless', 'dispatchafterresponse'], true)) {
                return [...$this->argReads($calls), $this->op('dispatch', $line, "$class queued", ['target' => $class, 'after' => in_array('aftercommit', $names, true)])];
            }
            if (in_array($class, self::QUIET, true)) {
                $out = $this->argReads($calls);
                foreach ($calls as $c) { // Cache::lock(...)->get(fn), Cache::remember(..., fn)
                    foreach ($c['args'] as $a) {
                        if (in_array($class, ['Cache', 'Redis'], true) && ($a->value instanceof Expr\Closure || $a->value instanceof Expr\ArrowFunction)) {
                            $out[] = ['fn', $this->closure($a->value)];
                        }
                    }
                }

                return $out;
            }
            if (in_array($class, ['self', 'static', 'parent'], true)) {
                return $this->own($calls[0]);
            }

            return $this->query($root, $calls, $names);
        }
        if ($root instanceof Expr\Variable && $root->name === 'this') {
            return $this->own($calls[0]);
        }
        if ($root instanceof Expr\Variable && isset($this->responses[$root->name])) {
            return in_array('throw', $names, true) ? [['need', $this->responses[$root->name]]] : [];
        }
        if ($root instanceof Expr\Variable && isset($this->sources[$root->name])) {
            return $this->iterate($this->sources[$root->name], $calls, $names) ?? $this->argReads($calls);
        }
        if ($root instanceof Expr\Variable && is_string($root->name) && isset($this->lists[$root->name])) {
            return $this->argReads($calls);
        }
        if ($root instanceof Expr\Variable && is_string($root->name) && isset($this->fresh[$root->name]) && array_intersect($names, ['save', 'savequietly', 'saveorfail'])) {
            $model = $this->fresh[$root->name];
            $table = $this->tableOf($model);
            $sets = $this->pending[$table] ?? [];
            unset($this->fresh[$root->name], $this->pending[$table]);

            return [...$this->argReads($calls), $this->op('insert', $line, "$table insert", ['table' => $table, 'model' => $model,
                'columns' => array_keys(array_filter($sets, fn ($v) => ! preg_match(self::RANDOM, $v))), 'keyed' => false, 'checks' => false, 'change' => false])];
        }
        if ($model = $this->modelOf($root)) {
            return $this->onModel($model, $calls, $names);
        }
        if ($root instanceof Expr\PropertyFetch && $root->name instanceof Node\Identifier && $this->modelOf($root->var)) {
            $rel = $root->name->toString();
            $on = $this->relation($root);

            return [...$on, ...$this->onModel(Str::studly(Str::singular($rel)), $calls, $names)];
        }

        return $this->service($root, $calls, $line);
    }

    private function argReads(array $calls): array
    {
        $out = [];
        foreach ($calls as $c) {
            foreach ($c['args'] as $a) {
                if (! $a->value instanceof Expr\Closure) {
                    array_push($out, ...$this->reads($a->value));
                }
            }
        }

        return $out;
    }

    private function http(array $calls, array $names): array
    {
        $at = null;
        foreach ($names as $i => $n) {
            if (in_array($n, ['get', 'post', 'put', 'patch', 'delete', 'head', 'send'], true)) {
                $at = $i;
                break;
            }
        }
        if ($at === null) {
            return in_array('pool', $names, true) ? $this->unread($calls[0]['args'][0]->value ?? new Node\Name('pool'), 'Http::pool()') : [];
        }
        $verb = $names[$at];
        $args = $calls[$at]['args'];
        $url = $args[0] ?? null;
        $strings = $url ? (new NodeFinder)->findInstanceOf([$url], Node\Scalar\String_::class) : [];
        $parts = array_map(fn ($s) => $s->value, $strings);
        if ($url && ! $parts) {
            $parts = array_map(fn ($s) => $s->value, (new NodeFinder)->findInstanceOf([$url], Node\InterpolatedStringPart::class));
        }
        $path = $parts ? (string) collect($parts)->first(fn ($p) => str_contains($p, '/'), end($parts)) : 'a service';
        $path = parse_url($path, PHP_URL_PATH) ?: $path;
        $out = $this->argReads($calls);
        $op = $this->op('http', $calls[$at]['line'], strtoupper($verb).' '.Str::limit($path, 40), [
            'writes' => ! in_array($verb, ['get', 'head'], true),
            'key' => $this->key(array_merge(...array_column($calls, 'args'))),
            'timeout' => (bool) array_intersect($names, ['timeout', 'connecttimeout']),
            'retries' => in_array('retry', $names, true),
        ]);
        $out[] = $op;
        if (in_array('throw', $names, true) || (in_array('retry', $names, true))) {
            $out[] = ['need', $op[1]['id']];
        }

        // The operation goes last, so that an assignment can see it.
        if (end($out)[0] === 'need') {
            $need = array_pop($out);
            $out[array_key_last($out)][1]['need'] = $need[1];
        }

        return $out;
    }

    /** @param Node\Arg[] $args */
    private function key(array $args): ?string
    {
        $value = null;
        foreach ($args as $a) {
            if ($a->name && preg_match('/idempoten/i', $a->name->toString())) {
                $value = $a->value;
            }
        }
        foreach ((new NodeFinder)->findInstanceOf($args, Node\ArrayItem::class) as $item) {
            if ($item->key instanceof Node\Scalar\String_ && preg_match('/idempoten/i', $item->key->value)) {
                $value = $item->value;
            }
        }
        if (! $value && count($args) >= 2 && $args[0]->value instanceof Node\Scalar\String_ && preg_match('/idempoten/i', $args[0]->value->value)) {
            $value = $args[1]->value;
        }
        if (! $value) {
            return null;
        }

        return preg_match(self::RANDOM, $this->text($value)) || $this->usesRandom($value) ? 'random' : 'stable';
    }

    private function mail(array $calls, array $names, int $line): array
    {
        if (! array_intersect($names, ['send', 'queue', 'later', 'sendnow', 'raw', 'route', 'notify'])) {
            return [];
        }
        $new = (new NodeFinder)->findFirst(array_merge(...array_column($calls, 'args')), fn (Node $n) => $n instanceof Expr\New_ && $n->class instanceof Node\Name);

        return [...$this->argReads($calls), $this->op('mail', $line, ($new ? $new->class->getLast().' ' : '').'mail')];
    }

    private function query(Node\Name $root, array $calls, array $names): array
    {
        [$table, $model] = $this->start($root, $calls);
        if (! $table) {
            return $this->unread($root, $root->getLast().'::'.$calls[0]['name'].'()');
        }
        $source = $this->source($root, $calls);
        if ($steps = $this->iterate($source, $calls, $names)) {
            return $steps;
        }
        $extra = $this->argReads($calls);
        foreach ($calls as $c) {
            $name = strtolower($c['name']);
            if (in_array($name, self::KEYED, true) || in_array($name, self::INSERTS, true) || in_array($name, ['update', 'delete', 'forcedelete'], true)) {
                return [...$extra, $this->write($table, $model, $c, $this->columns($calls), $this->filters($table, $calls))];
            }
        }
        if ($last = array_intersect($names, self::READS)) {
            $one = array_intersect($last, ['first', 'firstorfail', 'find', 'findorfail', 'sole', 'firstwhere']);

            return [...$extra, $this->op('read', $calls[0]['line'], "read $table", ['with' => $source['with'], 'table' => $table, 'where' => $this->columns($calls), 'model' => $one ? $model : null, 'all' => $source['all'] && ! $source['limit']])];
        }
        if (count($calls) === 1 && preg_match(self::ACTS, $calls[0]['name'])) { // PaymentGateway::charge($order)
            return $this->service($root, $calls, $calls[0]['line']);
        }
        if (count($calls) === 1 && ! preg_match('/^(with|where|query|on|select|get|find|from|make|is|has|new|to|format)/i', $calls[0]['name'])) {
            return [...$extra, ...$this->unread($calls[0]['args'][0] ?? $root, $root->getLast()."::{$calls[0]['name']}()")];
        }

        return $extra;
    }

    /** each(), chunk() and their kin: a loop written as a call. */
    private function iterate(array $source, array $calls, array $names): ?array
    {
        foreach ($calls as $i => $c) {
            if (! in_array($names[$i], self::PAGED, true) || ! $c['args']) {
                continue;
            }
            $args = array_values(array_filter($c['args'], fn ($a) => $a->value instanceof Expr\Closure || $a->value instanceof Expr\ArrowFunction));
            if (! $args) {
                return $this->unread($c['args'][0], $c['name'].'() with a function passed by name');
            }
            $many = str_starts_with($names[$i], 'chunk');
            $read = $this->op('read', $c['line'], "read {$source['table']}", ['with' => $source['with'], 'table' => $source['table'], 'where' => $source['where'], 'all' => $source['all'] && ! $source['limit']]);
            $body = $this->closure($args[0]->value, $source, $many);

            return $many ? [$read, ['fn', $body]]
                : [$read, ['loop', $source['guards'], [['fn', $body]], ['inner' => $this->depth > 0, 'line' => $c['line'], 'source' => $source]]];
        }

        return null;
    }

    private function write(string $table, ?string $model, array $call, array $where, array $guards): array
    {
        $name = strtolower($call['name']);
        $first = ($call['args'][0] ?? null)?->value;
        if (in_array($name, self::KEYED, true)) {
            $columns = [];
            $keySource = $name === 'upsert' ? ($call['args'][1] ?? null)?->value : $first;
            if ($keySource instanceof Expr\Array_) {
                foreach ($keySource->items as $item) {
                    $k = $name === 'upsert' ? $item->value : $item->key;
                    if ($k instanceof Node\Scalar\String_) {
                        $columns[] = $k->value;
                    }
                }
            }
            $random = $first && $name !== 'insertorignore' && $name !== 'upsert' && (preg_match(self::RANDOM, $this->text($first)) || $this->usesRandom($first));

            return $this->op('insert', $call['line'], "$table insert", ['table' => $table, 'model' => $model, 'columns' => $random ? [] : $columns,
                'keyed' => ! $random, 'checks' => ! in_array($name, ['insertorignore', 'upsert'], true)]);
        }
        if (in_array($name, self::INSERTS, true)) {
            $change = in_array($name, ['increment', 'decrement'], true);
            $col = $first instanceof Node\Scalar\String_ ? '.'.$first->value : '';

            return $this->op('insert', $call['line'], $change ? "$table$col $name" : "$table insert",
                ['table' => $table, 'model' => $model, 'columns' => $change ? [] : $this->steady($first), 'keyed' => false, 'checks' => false, 'change' => $change]);
        }

        return $this->op('write', $call['line'], "$table $name", ['table' => $table, 'sets' => $this->sets($first), 'where' => $where,
            'claim' => $name === 'update' ? $guards : [], 'deletes' => $name !== 'update']);
    }

    /** Columns whose value is the same on every try. */
    private function steady(?Node $array): array
    {
        $out = [];
        foreach ($array instanceof Expr\Array_ ? $array->items : [] as $item) {
            if ($item->key instanceof Node\Scalar\String_ && ! preg_match(self::RANDOM, $this->text($item->value)) && ! $this->usesRandom($item->value)) {
                $out[] = $item->key->value;
            }
        }

        return $out;
    }

    private function sets(?Node $array): array
    {
        $out = [];
        foreach ($array instanceof Expr\Array_ ? $array->items : [] as $item) {
            if ($item->key instanceof Node\Scalar\String_) {
                $out[$item->key->value] = $this->text($item->value);
            }
        }

        return $out;
    }

    private function onModel(string $model, array $calls, array $names): array
    {
        $table = $this->tableOf($model);
        $c = $calls[0];
        $extra = $this->argReads($calls);
        if (in_array($names[0], ['save', 'savequietly', 'saveorfail', 'push'], true)) {
            $sets = $this->pending[$table] ?? [];
            unset($this->pending[$table]);

            return [...$extra, $this->op('write', $c['line'], "$table update", ['table' => $table, 'sets' => $sets, 'where' => ['id'], 'claim' => [], 'deletes' => false])];
        }
        if (in_array($names[0], ['update', 'updateorfail', 'updatequietly', 'forcefill', 'fill'], true)) {
            $sets = $this->sets(($c['args'][0] ?? null)?->value) + ($this->pending[$table] ?? []);
            if (in_array($names[0], ['fill', 'forcefill'], true) && ! in_array('save', $names, true)) {
                $this->pending[$table] = $sets;

                return $extra;
            }

            return [...$extra, $this->op('write', $c['line'], "$table update", ['table' => $table, 'sets' => $sets, 'where' => ['id'], 'claim' => [], 'deletes' => false])];
        }
        if (in_array($names[0], ['delete', 'forcedelete', 'increment', 'decrement', 'touch'], true)) {
            return $names[0] === 'touch' ? [] : [...$extra, $this->write($table, $model, $c, ['id'], [])];
        }
        if (in_array($names[0], ['notify', 'notifynow'], true)) {
            return $this->mail($calls, $names, $c['line']);
        }
        if (in_array($names[0], ['load', 'loadmissing'], true)) {
            $this->remember($c['args']);

            return [$this->op('read', $c['line'], "load for $table", ['table' => '', 'where' => ['id']])];
        }
        if (in_array($names[0], ['refresh', 'fresh'], true)) {
            return [$this->op('read', $c['line'], "read $table", ['table' => $table, 'where' => ['id'], 'model' => $model, 'reload' => true])];
        }
        if (count($calls) > 1) { // $order->items()->create([...])
            $relTable = $this->tableOf(Str::studly(Str::singular($c['name'])));
            foreach (array_slice($calls, 1) as $next) {
                $n = strtolower($next['name']);
                if (in_array($n, self::KEYED, true) || in_array($n, self::INSERTS, true) || in_array($n, ['update', 'delete'], true)) {
                    return [...$extra, $this->write($relTable, null, $next, ['id'], $this->filters($relTable, array_slice($calls, 1)))];
                }
                if (in_array($n, self::READS, true)) {
                    return [...$extra, $this->op('read', $next['line'], "read $relTable", ['table' => $relTable, 'where' => ['id']])];
                }
            }
        }

        return $this->service(new Expr\Variable(Str::camel($model)), $calls, $c['line']);
    }

    private function own(array $call): array
    {
        $method = $this->class->getMethod($call['name']);
        if (! $method || $this->inlined > 3) {
            return in_array($call['name'], ['fail'], true) ? [['exit', 'throw']]
                : (in_array($call['name'], ['release', 'delete'], true) ? [['exit', 'throw']] : $this->unread(new Node\Name('x', ['startLine' => $call['line']]), "\$this->{$call['name']}()"));
        }
        if (++$this->followed > 100) {
            throw new Unreadable('This class calls its own methods more than 100 times. Paste one job at a time.');
        }
        $this->methods[$call['name']] = $method;
        foreach ($method->params as $i => $p) {
            $this->param($p);
            $arg = ($call['args'][$i] ?? null)?->value;
            if ($arg && ($model = $this->modelOf($arg))) {
                $this->models[$p->var->name] = $model;
            }
            if ($arg instanceof Expr\Variable && is_string($arg->name)) {
                foreach (['sources', 'responses', 'claims', 'random'] as $map) {
                    if (isset($this->$map[$arg->name])) {
                        $this->$map[$p->var->name] = $this->$map[$arg->name];
                    }
                }
            }
        }
        $this->inlined++; // so that a method that calls itself ends
        $body = $this->block($method->stmts ?? []);
        $this->inlined--;

        return [...$this->argReads([$call]), ['fn', $body]];
    }

    /** A call on an injected object. Its name is all there is to go by. */
    private function service(Node $root, array $calls, int $line): array
    {
        $c = $calls[0];
        $name = ltrim($this->text($root), '$');
        $name = Str::afterLast($name, '->');
        if (preg_match(self::ACTS, $c['name'])) {
            $op = $this->op('http', $line, $name.($root instanceof Node\Name ? '::' : '->').$c['name'].'()', ['writes' => true, 'key' => $this->key($c['args']), 'timeout' => true, 'retries' => false, 'service' => true]);
            $op[1]['need'] = $op[1]['id'];

            return [...$this->argReads($calls), $op];
        }
        if (! preg_match('/^(get|find|fetch|is|has|to|format|info|error|warning|debug|log|first|count|map|filter|sum|pluck|json|body|id|make|add|set|with)/i', $c['name'])) {
            $this->notRead[] = "line $line: $name->{$c['name']}()";
        }

        return $this->argReads($calls);
    }
}
