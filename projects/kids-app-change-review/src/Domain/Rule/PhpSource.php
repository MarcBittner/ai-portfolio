<?php

declare(strict_types=1);

namespace Review\Domain\Rule;

/** Reads PHP with the language's own tokenizer, so comments and strings cannot pass for code. */
final class PhpSource
{
    /** @var list<\PhpToken> */
    private array $tokens;

    public function __construct(string $code)
    {
        $this->tokens = array_values(array_filter(
            \PhpToken::tokenize($code),
            static fn (\PhpToken $t) => !$t->is([T_WHITESPACE, T_COMMENT, T_DOC_COMMENT]),
        ));
    }

    /** @return array<string, int> array keys written as `'name' =>`, with their line */
    public function arrayKeys(): array
    {
        $keys = [];
        foreach ($this->tokens as $i => $t) {
            if ($t->is(T_CONSTANT_ENCAPSED_STRING) && ($this->tokens[$i + 1] ?? null)?->is(T_DOUBLE_ARROW)) {
                $keys[substr($t->text, 1, -1)] ??= $t->line;
            }
        }

        return $keys;
    }

    /** @return array<string, int> method names called with `->`, lowercased, with their line */
    public function methodCalls(): array
    {
        $calls = [];
        foreach ($this->tokens as $i => $t) {
            if ($t->is([T_OBJECT_OPERATOR, T_NULLSAFE_OBJECT_OPERATOR]) && '(' === ($this->tokens[$i + 2] ?? null)?->text) {
                $calls[strtolower($this->tokens[$i + 1]->text)] ??= $t->line;
            }
        }

        return $calls;
    }

    /** @return list<int> lines where SQL text is built from a variable */
    public function sqlBuiltFromVariables(): array
    {
        $lines = [];
        $count = \count($this->tokens);
        for ($i = 0; $i < $count; ++$i) {
            $t = $this->tokens[$i];
            if (!$t->is([T_CONSTANT_ENCAPSED_STRING, T_ENCAPSED_AND_WHITESPACE])
                || !preg_match('/\b(select\s.+\sfrom|insert\s+into|update\s+\w+\s+set|delete\s+from)\b/is', $t->text)) {
                continue;
            }
            // Scan to the end of the statement: a variable joined or interpolated into it is unbound input.
            for ($j = $i + 1; $j < $count && !\in_array($this->tokens[$j]->text, [';', ',', '['], true); ++$j) {
                if ($this->tokens[$j]->is(T_VARIABLE)) {
                    $lines[] = $t->line;
                    break;
                }
            }
        }

        return $lines;
    }

    /** @return list<array{name: string, line: int, calls: list<string>}> methods carrying a #[Route] attribute */
    public function routes(): array
    {
        $routes = [];
        $pending = null;
        $open = null;
        $depth = 0;
        foreach ($this->tokens as $i => $t) {
            if ($t->is(T_ATTRIBUTE) && 'Route' === ($this->tokens[$i + 1] ?? null)?->text) {
                $pending = ['path' => trim($this->tokens[$i + 3]->text ?? '', "'\""), 'line' => $t->line];
            } elseif (null !== $pending && null === $open && $t->is(T_FUNCTION)) {
                $open = ['name' => $pending['path'], 'line' => $pending['line'], 'calls' => []];
                $depth = 0;
            } elseif (null !== $open) {
                if ('{' === $t->text || $t->is(T_CURLY_OPEN)) {
                    ++$depth;
                } elseif ('}' === $t->text) {
                    if (0 === --$depth) {
                        $routes[] = $open;
                        $open = $pending = null;
                    }
                } elseif ($t->is([T_OBJECT_OPERATOR, T_NULLSAFE_OBJECT_OPERATOR])) {
                    $open['calls'][] = strtolower($this->tokens[$i + 1]->text ?? '');
                }
            }
        }

        return $routes;
    }
}
