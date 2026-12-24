<?php
declare(strict_types=1);

namespace ThemeKeeper;

/** Reads PHP by its tokens. Nothing here runs the code it reads. */
final class Php {
	/** @return ?string the first syntax error, or null */
	public static function error( string $code ): ?string {
		try {
			token_get_all( $code, TOKEN_PARSE );
			return null;
		} catch ( \ParseError $e ) {
			return 'line ' . $e->getLine() . ': ' . $e->getMessage();
		}
	}

	/** Text without comments and with single spaces, to tell an edit from a new indent. */
	public static function normal( string $code ): string {
		$out = '';
		foreach ( \PhpToken::tokenize( str_starts_with( ltrim( $code ), '<?php' ) ? $code : "<?php\n$code" ) as $t ) {
			$out .= $t->is( array( T_COMMENT, T_DOC_COMMENT, T_OPEN_TAG ) ) ? ' ' : $t->text;
		}
		return trim( preg_replace( '/\s+/', ' ', $out ) ?? '' );
	}

	/**
	 * The statements at the outer level of a file, in order.
	 *
	 * @return list<array{name:?string,text:string}> name is set for a function
	 */
	public static function statements( string $code ): array {
		$out   = array();
		$text  = '';
		$name  = null;
		$depth = 0;
		$want  = false;
		$first = null;
		$paren = array(); // For each open bracket, the control word in front of it: if ( ... ) : opens a block too.
		$word  = null;
		$all   = \PhpToken::tokenize( $code );
		$next  = static function ( int $i ) use ( $all ): ?\PhpToken {
			while ( isset( $all[ ++$i ] ) && $all[ $i ]->isIgnorable() ); // phpcs:ignore Generic.CodeAnalysis.EmptyStatement
			return $all[ $i ] ?? null;
		};
		foreach ( $all as $i => $t ) {
			if ( $t->is( array( T_OPEN_TAG, T_CLOSE_TAG, T_INLINE_HTML ) ) && 0 === $depth ) {
				continue;
			}
			$text .= $t->text;
			if ( $t->isIgnorable() ) {
				continue;
			}
			$first ??= $t->id;
			if ( 0 === $depth && $t->is( T_FUNCTION ) && T_FUNCTION === $first ) {
				$want = true;
			} elseif ( $want && $t->is( T_STRING ) ) {
				$name = $t->text;
				$want = false;
			}
			$sign = $t->id < 256; // A lone bracket inside a text has the same letter and another id.
			if ( ( $sign && $t->is( array( '{', '(', '[' ) ) ) || $t->is( array( T_CURLY_OPEN, T_DOLLAR_OPEN_CURLY_BRACES, T_ATTRIBUTE ) ) ) {
				++$depth;
				$paren[] = $word;
			} elseif ( $sign && $t->is( array( '}', ')', ']' ) ) ) {
				--$depth;
				if ( array_pop( $paren ) && $next( $i )?->is( ':' ) ) {
					++$depth;
					$paren[] = null;
				}
			} elseif ( $t->is( array( T_ENDIF, T_ENDFOREACH, T_ENDFOR, T_ENDWHILE, T_ENDSWITCH ) ) ) {
				--$depth;
				array_pop( $paren );
			}
			$word = $t->is( array( T_IF, T_FOREACH, T_FOR, T_WHILE, T_SWITCH ) ) ? $t->id : null;
			if ( 0 === $depth && $t->is( '}' ) && $next( $i )?->is( array( T_ELSE, T_ELSEIF, T_CATCH, T_FINALLY, ';' ) ) ) {
				continue;
			}
			if ( 0 === $depth && $sign && $t->is( array( '}', ';' ) ) ) {
				$out[] = array( 'name' => $name, 'text' => trim( $text ) );
				$text  = '';
				$name  = null;
				$first = null;
			}
		}
		return $out;
	}

	/**
	 * Every named function outside a class, and whether a child theme may define it first.
	 *
	 * @return array<string,array{text:string,guarded:bool}>
	 */
	public static function functions( string $code ): array {
		$out = array();
		foreach ( self::statements( $code ) as $s ) {
			if ( null !== $s['name'] ) {
				$out[ $s['name'] ] = array( 'text' => $s['text'], 'guarded' => false );
			} elseif ( preg_match( '/^(?:\/\*.*?\*\/\s*|(?:\/\/|#)[^\n]*\n\s*)*if\s*\(\s*!\s*function_exists\s*\(\s*[\'"](\w+)[\'"]\s*\)\s*\)\s*[{:](.*)(?:\}|\bendif\s*;)$/s', $s['text'], $m ) ) {
				foreach ( self::statements( "<?php\n" . $m[2] ) as $in ) {
					if ( $in['name'] === $m[1] ) {
						$out[ $m[1] ] = array( 'text' => $in['text'], 'guarded' => true );
					}
				}
			}
		}
		return $out;
	}

	/** @return list<string> classes, interfaces, traits and enums that a piece of code declares */
	public static function classes( string $code ): array {
		$all = array_values( array_filter( \PhpToken::tokenize( "<?php\n" . $code ), static fn( $t ) => ! $t->isIgnorable() ) );
		$out = array();
		foreach ( $all as $i => $t ) {
			if ( $t->is( array( T_CLASS, T_INTERFACE, T_TRAIT, T_ENUM ) ) && ( $all[ $i + 1 ] ?? null )?->is( T_STRING ) ) {
				$out[] = $all[ $i + 1 ]->text;
			}
		}
		return $out;
	}

	/** Whether a line after this text is PHP, and not HTML around it. */
	public static function inside( string $before ): bool {
		$all  = \PhpToken::tokenize( $before );
		$last = end( $all );
		return $last && ! $last->is( array( T_INLINE_HTML, T_CLOSE_TAG ) );
	}

	/** Whether template lines can run alone, in a function: complete PHP that ends in the mode it began in. */
	public static function stands_alone( string $block, bool $php ): bool {
		$code = ( $php ? "<?php\n" : '' ) . $block . "\n";
		return null === self::error( $code ) && self::inside( $code ) === $php;
	}

	/** @return ?array{add:string,hook:string,rest:string} where a function is hooked by name */
	public static function hooked( string $code, string $name ): ?array {
		$rx = '/\b(add_action|add_filter)\s*\(\s*[\'"]([\w\/-]+)[\'"]\s*,\s*[\'"]' . preg_quote( $name, '/' ) . '[\'"]\s*((?:,\s*\d+\s*){0,2})\)/';
		if ( ! preg_match( $rx, self::normal( $code ), $m ) ) {
			return null;
		}
		return array( 'add' => $m[1], 'hook' => $m[2], 'rest' => rtrim( $m[3] ) );
	}

	/** @return list<string> variables a template block reads but does not set itself */
	public static function outside_variables( string $block ): array {
		$free = array( '$post', '$wp_query', '$_GET', '$_POST', '$_SERVER', '$_COOKIE', '$GLOBALS' );
		$set  = array();
		$out  = array();
		$all  = array_values( array_filter( \PhpToken::tokenize( $block ), static fn( $t ) => ! $t->isIgnorable() ) );
		foreach ( $all as $i => $t ) {
			if ( ! $t->is( T_VARIABLE ) || in_array( $t->text, $free, true ) ) {
				continue;
			}
			$next = $all[ $i + 1 ] ?? null;
			$prev = $all[ $i - 1 ] ?? null;
			if ( ( $next && $next->is( '=' ) ) || ( $prev && ( $prev->is( T_AS ) || ( $prev->is( T_DOUBLE_ARROW ) && ( $all[ $i - 3 ] ?? null )?->is( T_AS ) ) ) ) ) {
				$set[ $t->text ] = true;
			} elseif ( ! isset( $set[ $t->text ] ) ) {
				$out[ $t->text ] = true;
			}
		}
		return array_keys( $out );
	}

	/** @return list<string> hooks that a few template lines fire, in order */
	public static function fired( string $lines ): array {
		$rx = '/\bdo_action\s*\(\s*[\'"]([\w\/-]+)[\'"]|\b(wp_body_open|wp_footer|wp_head)\s*\(\s*\)/';
		preg_match_all( $rx, $lines, $m, PREG_SET_ORDER );
		return array_map( static fn( $x ) => '' !== $x[1] ? $x[1] : $x[2], $m );
	}
}
