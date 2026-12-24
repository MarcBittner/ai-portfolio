<?php
declare(strict_types=1);

namespace ThemeKeeper;

/**
 * Three-way merge of one file: as shipped, as edited, as in the new version.
 *
 * Unlike git, changes in neighbouring lines do not conflict. Only changes to the same lines do.
 */
final class Merge {
	/**
	 * Each region has its kind (stable, mine, theirs, same or conflict), the three texts, the first line in the shipped
	 * and in the new file, and for a conflict the word by word combination, or null when both changed the same words.
	 *
	 * @var list<array{kind:string,base:list<string>,mine:list<string>,theirs:list<string>,both:?list<string>,base_at:int,new_at:int}>
	 */
	public array $regions = array();

	private function __construct( private string $glue ) {}

	public static function lines( string $base, string $mine, string $theirs ): self {
		return self::parts( self::split( $base ), self::split( $mine ), self::split( $theirs ), "\n" );
	}

	/** @return list<string> */
	public static function split( string $text ): array {
		$text = str_replace( array( "\r\n", "\r" ), "\n", $text );
		if ( '' === $text ) {
			return array();
		}
		return explode( "\n", str_ends_with( $text, "\n" ) ? substr( $text, 0, -1 ) : $text );
	}

	/**
	 * @param list<string> $base
	 * @param list<string> $mine
	 * @param list<string> $theirs
	 */
	private static function parts( array $base, array $mine, array $theirs, string $glue ): self {
		$out = new self( $glue );
		$a   = Diff::hunks( $base, $mine );
		$b   = Diff::hunks( $base, $theirs );
		$at  = 0;
		$new = 0;
		while ( $a || $b ) {
			$lo     = min( $a[0][0] ?? PHP_INT_MAX, $b[0][0] ?? PHP_INT_MAX );
			$from_a = array();
			$from_b = array();
			$hi     = $lo;
			// Grow the region while either side has a change that touches it.
			while ( true ) {
				if ( $a && self::touches( $a[0], $lo, $hi, $from_a, $from_b ) ) {
					$from_a[] = $h = array_shift( $a );
				} elseif ( $b && self::touches( $b[0], $lo, $hi, $from_b, $from_a ) ) {
					$from_b[] = $h = array_shift( $b );
				} else {
					break;
				}
				$hi = max( $hi, $h[1] );
			}
			if ( $lo > $at ) {
				$same = array_slice( $base, $at, $lo - $at );
				$out->add( 'stable', $same, $same, $same, $at, $new );
				$new += $lo - $at;
			}
			$old = array_slice( $base, $lo, $hi - $lo );
			$m   = self::apply( $base, $mine, $from_a, $lo, $hi );
			$t   = self::apply( $base, $theirs, $from_b, $lo, $hi );
			$out->add( self::kind( $from_a, $from_b, $m, $t ), $old, $m, $t, $lo, $new );
			$new += count( $t );
			$at   = $hi;
		}
		if ( $at < count( $base ) ) {
			$same = array_slice( $base, $at );
			$out->add( 'stable', $same, $same, $same, $at, $new );
		}
		return $out;
	}

	/**
	 * @param array{int,int,int,int} $h
	 * @param list<array{int,int,int,int}> $own
	 * @param list<array{int,int,int,int}> $other
	 */
	private static function touches( array $h, int $lo, int $hi, array $own, array $other ): bool {
		if ( ! $own && ! $other ) {
			return $h[0] === $lo;
		}
		if ( $h[0] < $hi ) {
			return true;
		}
		// Two inserts at one point: nobody can know which comes first.
		foreach ( $other as $o ) {
			if ( $h[0] === $h[1] && $o[0] === $o[1] && $o[0] === $h[0] ) {
				return true;
			}
		}
		return false;
	}

	/**
	 * @param list<string> $base
	 * @param list<string> $side
	 * @param list<array{int,int,int,int}> $hunks
	 * @return list<string>
	 */
	private static function apply( array $base, array $side, array $hunks, int $lo, int $hi ): array {
		$out = array();
		$at  = $lo;
		foreach ( $hunks as $h ) {
			array_push( $out, ...array_slice( $base, $at, $h[0] - $at ), ...array_slice( $side, $h[2], $h[3] - $h[2] ) );
			$at = $h[1];
		}
		array_push( $out, ...array_slice( $base, $at, $hi - $at ) );
		return $out;
	}

	/**
	 * @param list<mixed> $a
	 * @param list<mixed> $b
	 * @param list<string> $mine
	 * @param list<string> $theirs
	 */
	private static function kind( array $a, array $b, array $mine, array $theirs ): string {
		if ( ! $b ) {
			return 'mine';
		}
		if ( ! $a ) {
			return 'theirs';
		}
		return $mine === $theirs ? 'same' : 'conflict';
	}

	/**
	 * @param list<string> $base
	 * @param list<string> $mine
	 * @param list<string> $theirs
	 */
	private function add( string $kind, array $base, array $mine, array $theirs, int $base_at, int $new_at ): void {
		$both = 'conflict' === $kind && "\n" === $this->glue ? self::combine( $base, $mine, $theirs ) : null;

		$this->regions[] = compact( 'kind', 'base', 'mine', 'theirs', 'both', 'base_at', 'new_at' );
	}

	/**
	 * @param list<string> $base
	 * @param list<string> $mine
	 * @param list<string> $theirs
	 * @return ?list<string>
	 */
	private static function combine( array $base, array $mine, array $theirs ): ?array {
		if ( ! $base ) {
			return array( ...$theirs, ...$mine );
		}
		if ( ! $mine || ! $theirs ) {
			return null;
		}
		$words = array();
		foreach ( array( $base, $mine, $theirs ) as $x ) {
			$w = preg_split( '/(\w+|\s+|\W)/u', implode( "\n", $x ), -1, PREG_SPLIT_DELIM_CAPTURE | PREG_SPLIT_NO_EMPTY );
			if ( false === $w ) {
				return null; // Not UTF-8: a person has to read these lines.
			}
			$words[] = $w;
		}
		$m = self::parts( $words[0], $words[1], $words[2], '' );
		foreach ( $m->regions as $r ) {
			if ( 'conflict' === $r['kind'] ) {
				return null;
			}
		}
		return explode( "\n", $m->text() );
	}

	/** @param array<int,string> $choice region number => mine, theirs or both; also used to leave an edit out */
	public function text( array $choice = array() ): string {
		$out = array();
		foreach ( $this->regions as $i => $r ) {
			$pick = $choice[ $i ] ?? ( 'conflict' === $r['kind'] ? '' : ( 'mine' === $r['kind'] ? 'mine' : 'theirs' ) );
			if ( ! in_array( $pick, array( 'mine', 'theirs', 'both' ), true ) || ! is_array( $r[ $pick ] ) ) {
				throw new \LogicException( "Lines changed on both sides at line {$r['new_at']} are not decided." );
			}
			array_push( $out, ...$r[ $pick ] );
		}
		return implode( $this->glue, $out ) . ( $out && "\n" === $this->glue ? "\n" : '' );
	}
}
