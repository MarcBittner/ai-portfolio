<?php
declare(strict_types=1);

namespace ThemeKeeper;

/** Shortest line difference (Myers, 1986). */
final class Diff {
	private const MOST_CHANGES = 600;

	/**
	 * @param list<string> $a
	 * @param list<string> $b
	 * @return list<array{int,int,int,int}> changed ranges as [a from, a to, b from, b to], ends excluded
	 */
	public static function hunks( array $a, array $b ): array {
		$n   = count( $a );
		$m   = count( $b );
		$pre = 0;
		while ( $pre < $n && $pre < $m && $a[ $pre ] === $b[ $pre ] ) {
			++$pre;
		}
		$post = 0;
		while ( $post < $n - $pre && $post < $m - $pre && $a[ $n - 1 - $post ] === $b[ $m - 1 - $post ] ) {
			++$post;
		}
		$a = array_slice( $a, $pre, $n - $pre - $post );
		$b = array_slice( $b, $pre, $m - $pre - $post );
		if ( ! $a && ! $b ) {
			return array();
		}
		$pairs = $a && $b ? self::pairs( $a, $b ) : array();
		$out   = array();
		$i     = 0;
		$j     = 0;
		foreach ( array( ...$pairs, array( count( $a ), count( $b ) ) ) as list( $x, $y ) ) {
			if ( $x > $i || $y > $j ) {
				$out[] = array( $pre + $i, $pre + $x, $pre + $j, $pre + $y );
			}
			$i = $x + 1;
			$j = $y + 1;
		}
		return $out;
	}

	/**
	 * @param list<string> $a
	 * @param list<string> $b
	 * @return list<array{int,int}> equal lines, in order
	 */
	private static function pairs( array $a, array $b ): array {
		$n     = count( $a );
		$m     = count( $b );
		$v     = array( 1 => 0 );
		$trace = array();
		for ( $d = 0; $d <= min( $n + $m, self::MOST_CHANGES ); $d++ ) {
			$trace[] = $v;
			for ( $k = -$d; $k <= $d; $k += 2 ) {
				$x = ( -$d === $k || ( $d !== $k && $v[ $k - 1 ] < $v[ $k + 1 ] ) ) ? $v[ $k + 1 ] : $v[ $k - 1 ] + 1;
				$y = $x - $k;
				while ( $x < $n && $y < $m && $a[ $x ] === $b[ $y ] ) {
					++$x;
					++$y;
				}
				$v[ $k ] = $x;
				if ( $x >= $n && $y >= $m ) {
					return self::back( $trace, $n, $m );
				}
			}
		}
		return array(); // Too different to line up: the whole block counts as one change.
	}

	/**
	 * @param list<array<int,int>> $trace
	 * @return list<array{int,int}>
	 */
	private static function back( array $trace, int $x, int $y ): array {
		$out = array();
		for ( $d = count( $trace ) - 1; $d >= 0; $d-- ) {
			$v  = $trace[ $d ];
			$k  = $x - $y;
			$pk = ( -$d === $k || ( $d !== $k && $v[ $k - 1 ] < $v[ $k + 1 ] ) ) ? $k + 1 : $k - 1;
			$px = $v[ $pk ] ?? 0;
			$py = $px - $pk;
			while ( $x > $px && $y > $py && $x > 0 && $y > 0 ) {
				$out[] = array( --$x, --$y );
			}
			$x = $px;
			$y = $py;
		}
		return array_reverse( $out );
	}
}
