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
		$fonts = 0;
		$flush = static function () use ( &$text, &$stack, &$out ): void {
			$line = trim( $text );
			$text = '';
			$at   = strpos( $line, ':' );
			if ( ! $stack || ! $at ) {
				return;
			}
			$selector = (string) array_pop( $stack );
			$media    = implode( ' { ', $stack );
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
				$name    = self::tidy( $text );
				$stack[] = '@font-face' === $name && ++$fonts > 1 ? "$name ($fonts)" : $name;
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

	/**
	 * Rules that count only as a whole, such as an animation or a font: half of one would replace the full one.
	 *
	 * @param array<string,array{media:string,selector:string,prop:string,value:string}> $css
	 * @return array{array<string,string>,array<string,array{media:string,selector:string,prop:string,value:string}>} name => text, and the other declarations
	 */
	public static function whole( array $css ): array {
		$parts = array();
		$rest  = array();
		foreach ( $css as $k => $d ) {
			if ( str_starts_with( $d['selector'], '@' ) ) {
				$parts[ ( '' !== $d['media'] ? $d['media'] . ' { ' : '' ) . $d['selector'] ][''][] = "  {$d['prop']}: {$d['value']};\n";
			} elseif ( preg_match( '/@(-\w+-)?keyframes [^{]+$/', $d['media'] ) ) {
				$parts[ $d['media'] ][ $d['selector'] ][] = "{$d['prop']}: {$d['value']};";
			} else {
				$rest[ $k ] = $d;
			}
		}
		$out = array();
		foreach ( $parts as $name => $steps ) {
			$text = '';
			foreach ( $steps as $step => $lines ) {
				$text .= '' === $step ? implode( '', $lines ) : "  $step { " . implode( ' ', $lines ) . " }\n";
			}
			$out[ $name ] = preg_replace( '/ \(\d+\)$/', '', $name ) . " {\n$text" . str_repeat( '}', substr_count( $name, ' { ' ) + 1 );
		}
		return array( $out, $rest );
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
