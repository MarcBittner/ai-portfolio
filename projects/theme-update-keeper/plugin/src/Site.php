<?php
declare(strict_types=1);

namespace ThemeKeeper;

/** Installs a built child theme for the sample shop and asks the running WordPress what visitors would get. */
final class Site {
	private const KEEP = 200;

	/** @param array<string,string> $files */
	public static function install( array $files ): string {
		$id  = substr( hash( 'sha256', (string) wp_json_encode( $files ) ), 0, 12 );
		$dir = WP_CONTENT_DIR . "/keeper-built/child-$id";
		if ( is_dir( $dir ) ) {
			touch( $dir );
			return $id;
		}
		// Written aside and renamed, so that a second visitor never sees half a theme.
		$tmp = WP_CONTENT_DIR . '/keeper-built/.' . wp_generate_password( 12, false );
		foreach ( $files as $f => $text ) {
			wp_mkdir_p( dirname( "$tmp/$f" ) );
			file_put_contents( "$tmp/$f", $text );
		}
		if ( ! @rename( $tmp, $dir ) ) {
			self::remove( $tmp );
		}
		$all = glob( WP_CONTENT_DIR . '/keeper-built/child-*' ) ?: array();
		if ( count( $all ) > self::KEEP ) {
			usort( $all, static fn( $a, $b ) => (int) filemtime( $a ) <=> (int) filemtime( $b ) );
			array_map( array( self::class, 'remove' ), array_slice( $all, 0, count( $all ) - self::KEEP ) );
		}
		return $id;
	}

	private static function remove( string $dir ): void {
		foreach ( array_keys( Files::read( $dir ) ) as $f ) {
			unlink( "$dir/$f" );
			if ( str_contains( $f, '/' ) ) {
				@rmdir( dirname( "$dir/$f" ) );
			}
		}
		@rmdir( $dir );
	}

	/**
	 * @param ?string $child id of an installed child theme, or null to check only today's site and the plain update
	 * @return array<string,mixed>
	 */
	public static function check( ?string $child ): array {
		$lock = fopen( WP_CONTENT_DIR . '/keeper-built/lock', 'c' );
		if ( ! $lock || ! flock( $lock, LOCK_EX | LOCK_NB ) ) {
			// Each check asks this same server for pages. Two at once could wait for each other.
			throw new \RuntimeException( 'busy' );
		}
		try {
			$out = array();
			foreach ( array_filter( array( 'today' => 'today', 'update' => 'update', 'child' => $child ? "child-$child" : null ) ) as $k => $site ) {
				$out[ $k ] = self::look( $site );
			}
			return $out;
		} finally {
			flock( $lock, LOCK_UN );
		}
	}

	/** @return array{edits:array<string,bool>,hole:bool,current:bool,ms:int,at:string} */
	private static function look( string $site ): array {
		$start = microtime( true );
		$page  = self::get( "/?keeper_site=$site" );
		preg_match_all( '#<link rel=.stylesheet.[^>]*href=.([^\'"]+/(?:themes|keeper-built)/[^\'"]+)#', $page, $m );
		$css = '';
		foreach ( $m[1] as $url ) {
			$css .= self::get( (string) wp_parse_url( html_entity_decode( $url ), PHP_URL_PATH ) ) . "\n";
		}
		$edits = array();
		foreach ( Sample::looks() as $id => $look ) {
			$edits[ $id ] = $look['test']( $page, $css );
		}
		$searched = self::get( "/?keeper_site=$site&keeper_probe=1" );
		return array(
			'edits'   => $edits,
			'hole'    => Sample::open_hole( $searched ),
			'current' => str_contains( $page, '>Privacy</a>' ),
			'ms'      => (int) round( 1000 * ( microtime( true ) - $start ) ),
			'at'      => gmdate( 'H:i:s' ),
		);
	}

	private static function get( string $path ): string {
		$res  = wp_remote_get( 'http://127.0.0.1:' . KEEPER_PORT . $path, array( 'timeout' => 15, 'redirection' => 0 ) );
		$code = wp_remote_retrieve_response_code( $res );
		if ( 200 !== $code ) {
			throw new \UnexpectedValueException( 'The shop did not answer the check as it should (' . ( $code ?: 'no answer' ) . ').' );
		}
		return wp_remote_retrieve_body( $res );
	}
}
