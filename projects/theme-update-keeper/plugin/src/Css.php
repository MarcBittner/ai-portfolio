<?php
declare(strict_types=1);

namespace ThemeKeeper;

/** Reads a stylesheet as a list of declarations, each with its selector and the @media around it. */
final class Css {
	/** @return array<string,array{media:string,selector:string,prop:string,value:string}> last declaration of each wins */
	public static function read( string $css ): array {
		$css   = preg_replace( '#/\*.*?\*/#s', ' ', $css ) ?? '';
		$out   = array();
		$stack = array();
		$text  = '';
		$quote = '';
		$paren = 0;
		$flush = static function () use ( &$text, &$stack, &$out ): void {
			$line = trim( $text );
			$text = '';
			$at   = strpos( $line, ':' );
			if ( ! $stack || ! $at ) {
				return;
			}
			$selector = (string) array_pop( $stack );
			$media    = implode( ' ', $stack );
			$stack[]  = $selector;
			$name     = trim( substr( $line, 0, $at ) );
			$prop     = str_starts_with( $name, '--' ) ? $name : strtolower( $name );

			$out[ "$media|$selector|$prop" ] = array(
				'media'    => $media,
				'selector' => $selector,
				'prop'     => $prop,
				'value'    => self::tidy( substr( $line, $at + 1 ) ),
			);
		};
		foreach ( str_split( $css ) as $c ) {
			if ( '' !== $quote ) {
				$text .= $c;
				$quote = $c === $quote ? '' : $quote;
			} elseif ( '"' === $c || "'" === $c ) {
				$text .= $c;
				$quote = $c;
			} elseif ( '(' === $c || ')' === $c ) {
				$text .= $c;
				$paren = max( 0, $paren + ( '(' === $c ? 1 : -1 ) );
			} elseif ( $paren ) {
				$text .= $c;
			} elseif ( '{' === $c ) {
				$stack[] = self::tidy( $text );
				$text    = '';
			} elseif ( ';' === $c ) {
				$flush();
			} elseif ( '}' === $c ) {
				$flush();
				array_pop( $stack );
			} else {
				$text .= $c;
			}
		}
		return $out;
	}

	private static function tidy( string $s ): string {
		return trim( preg_replace( '/\s+/', ' ', $s ) ?? '' );
	}

	/**
	 * Selectors of the new version that look most like a rule that is gone: they share its declarations.
	 *
	 * @param array<string,array{media:string,selector:string,prop:string,value:string}> $old
	 * @param array<string,array{media:string,selector:string,prop:string,value:string}> $new
	 * @return list<array{selector:string,same:int,of:int}>
	 */
	public static function successors( array $old, array $new, string $media, string $selector ): array {
		$had   = array();
		$known = array();
		foreach ( $old as $d ) {
			if ( $d['media'] !== $media ) {
				continue;
			}
			$known[ $d['selector'] ] = true;
			if ( $d['selector'] === $selector ) {
				$had[ $d['prop'] . ':' . $d['value'] ] = true;
			}
		}
		$score = array();
		foreach ( $new as $d ) {
			if ( $d['media'] === $media && ! isset( $known[ $d['selector'] ] ) && isset( $had[ $d['prop'] . ':' . $d['value'] ] ) ) {
				$score[ $d['selector'] ] = ( $score[ $d['selector'] ] ?? 0 ) + 1;
			}
		}
		arsort( $score );
		$out = array();
		foreach ( array_slice( $score, 0, 3, true ) as $s => $n ) {
			if ( 2 * $n >= count( $had ) ) {
				$out[] = array( 'selector' => (string) $s, 'same' => $n, 'of' => count( $had ) );
			}
		}
		return $out;
	}
}
