<?php
declare(strict_types=1);

namespace ThemeKeeper;

/** The two things a merge can break in a Shopify file: a tag that is never closed, and the section's settings. */
final class Liquid {
	private const PAIRS = array( 'if', 'unless', 'for', 'case', 'capture', 'form', 'paginate', 'tablerow', 'comment', 'raw', 'doc', 'schema', 'style', 'stylesheet', 'javascript' );

	/** @return ?string the first fault, or null */
	public static function error( string $text ): ?string {
		$open = array();
		$skip = '';
		preg_match_all( '/\{%-?\s*(\w+).*?-?%\}/s', $text, $m, PREG_SET_ORDER | PREG_OFFSET_CAPTURE );
		foreach ( $m as $t ) {
			$tag  = $t[1][0];
			$line = substr_count( $text, "\n", 0, $t[0][1] ) + 1;
			if ( '' !== $skip && "end$skip" !== $tag ) {
				continue;
			}
			$skip = '';
			if ( in_array( $tag, self::PAIRS, true ) ) {
				$open[] = array( $tag, $line );
				$skip   = in_array( $tag, array( 'comment', 'raw', 'doc', 'schema' ), true ) ? $tag : '';
			} elseif ( str_starts_with( $tag, 'end' ) ) {
				$last = array_pop( $open );
				if ( null === $last || "end{$last[0]}" !== $tag ) {
					return "line $line: $tag does not close " . ( $last ? "{$last[0]} from line {$last[1]}" : 'anything' );
				}
			}
		}
		if ( $open ) {
			return "line {$open[0][1]}: {$open[0][0]} is never closed";
		}
		if ( preg_match( '/\{%-?\s*schema\s*-?%\}(.*?)\{%-?\s*endschema/s', $text, $s ) ) {
			json_decode( $s[1] );
			if ( JSON_ERROR_NONE !== json_last_error() ) {
				return 'the settings in the schema block are not valid JSON: ' . json_last_error_msg();
			}
		}
		return null;
	}
}
