<?php
declare(strict_types=1);

namespace ThemeKeeper;

use WP_Error;
use WP_REST_Request;
use WP_REST_Response;

final class Rest {
	private const MOST = 100_000;

	public static function register(): void {
		$routes = array(
			'plan'    => array( 'GET', 'plan' ),
			'check'   => array( 'POST', 'check' ),
			'package' => array( 'POST', 'package' ),
			'compare' => array( 'POST', 'compare' ),
		);
		foreach ( $routes as $path => list( $method, $fn ) ) {
			register_rest_route( 'keeper/v1', "/$path", array(
				'methods'             => $method,
				'permission_callback' => '__return_true',
				'callback'            => static function ( WP_REST_Request $r ) use ( $fn ) {
					try {
						return self::$fn( $r );
					} catch ( \InvalidArgumentException $e ) {
						return new WP_Error( 'keeper_input', $e->getMessage(), array( 'status' => 422 ) );
					} catch ( \LogicException $e ) {
						return new WP_Error( 'keeper_open', $e->getMessage(), array( 'status' => 409 ) );
					} catch ( \UnexpectedValueException $e ) {
						return new WP_Error( 'keeper_site', $e->getMessage(), array( 'status' => 424 ) );
					} catch ( \RuntimeException $e ) {
						return new WP_Error( 'keeper_busy', 'Another visitor is running a check. Try again in a few seconds.', array( 'status' => 409 ) );
					}
				},
			) );
		}
		add_filter( 'rest_post_dispatch', static function ( $res ) {
			$res->header( 'Cache-Control', 'private, no-store' );
			return $res;
		} );
	}

	/** @return array<string,string> */
	private static function choices( WP_REST_Request $r ): array {
		$c = $r->get_json_params()['choices'] ?? array();
		if ( ! is_array( $c ) || count( $c ) > 500 || array_filter( $c, static fn( $v ) => ! is_string( $v ) ) ) {
			throw new \InvalidArgumentException( 'The choices must be a list of texts.' );
		}
		return $c;
	}

	/** @return list<array<string,mixed>> */
	private static function shown( Planner $plan ): array {
		return array_map( static fn( $e ) => array_diff_key( $e, array_flip( array( 'css', 'region', 'hooked', 'function', 'code', 'php', 'block' ) ) ), $plan->edits() );
	}

	/** @return array<string,mixed> */
	private static function plan( WP_REST_Request $r ): array {
		$looks = array_map( static fn( $l ) => $l['looks_for'], Sample::looks() );
		return array( 'edits' => self::shown( Sample::plan() ), 'names' => array_map( static fn( $l ) => $l['name'], Sample::looks() ), 'looks_for' => $looks, 'probe' => Sample::PROBE );
	}

	/** @return array<string,mixed> */
	private static function check( WP_REST_Request $r ): array {
		$body = $r->get_json_params() ?? array();
		if ( empty( $body['build'] ) ) {
			return array( 'sites' => Site::check( null ) );
		}
		$b = new Builder( Sample::plan(), self::choices( $r ) );
		if ( $b->syntaxErrors() ) {
			throw new \LogicException( 'The child theme has a syntax error in ' . implode( ', ', array_keys( $b->syntaxErrors() ) ) . '.' );
		}
		$files = $b->files();
		$id    = Site::install( $files );
		return array( 'id' => $id, 'files' => $files, 'chosen' => $b->chosen, 'sites' => Site::check( $id ) );
	}

	/** The theme as a zip. The address has no extension, because the content depends on the choices. */
	private static function package( WP_REST_Request $r ): WP_REST_Response {
		$files = ( new Builder( Sample::plan(), self::choices( $r ) ) )->files();
		$tmp   = (string) tempnam( '/tmp', 'zip' );
		$zip   = new \ZipArchive();
		$zip->open( $tmp, \ZipArchive::OVERWRITE );
		foreach ( $files as $f => $text ) {
			$zip->addFromString( "harbor-child/$f", $text );
		}
		$zip->close();
		$bytes = (string) file_get_contents( $tmp );
		unlink( $tmp );
		add_filter( 'rest_pre_serve_request', static function () use ( $bytes ) {
			header( 'Content-Type: application/zip' );
			header( 'Content-Disposition: attachment; filename="harbor-child.zip"' );
			echo $bytes; // phpcs:ignore WordPress.Security.EscapeOutput -- a zip file.
			return true;
		} );
		return new WP_REST_Response();
	}

	/**
	 * A visitor's own file. It is read as text and never saved, installed or run.
	 *
	 * @return array<string,mixed>
	 */
	private static function compare( WP_REST_Request $r ): array {
		$p    = $r->get_json_params() ?? array();
		$file = $p['file'] ?? null;
		if ( ! is_string( $file ) || strlen( $file ) > 120 || ! preg_match( '#^(?:[\w-]+/)*[\w.-]+\.(php|css|liquid)$#', $file ) ) {
			throw new \InvalidArgumentException( 'Give the path inside the theme, such as header.php, style.css or sections/header.liquid.' );
		}
		$set = array();
		foreach ( array( 'shipped' => 'As shipped', 'live' => 'As edited', 'new' => 'New version' ) as $k => $label ) {
			$t = $p[ $k ] ?? null;
			if ( ! is_string( $t ) || '' === trim( $t ) ) {
				throw new \InvalidArgumentException( "“{$label}” is empty." );
			}
			if ( strlen( $t ) > self::MOST || substr_count( $t, "\n" ) > 3000 ) {
				throw new \InvalidArgumentException( "“{$label}” is too long. This demo reads up to 100,000 characters and 3,000 lines." );
			}
			if ( str_ends_with( $file, '.php' ) && null !== Php::error( $t ) ) {
				throw new \InvalidArgumentException( "“{$label}” is not valid PHP, " . Php::error( $t ) . '.' );
			}
			$set[ $k ] = array( $file => $t );
		}
		$plan = new Planner( $set['shipped'], $set['live'], $set['new'] );
		$b    = new Builder( $plan, self::choices( $r ), 'parent-theme-folder', 'Child theme' );
		$out  = array( 'edits' => self::shown( $plan ), 'chosen' => (object) $b->chosen, 'open' => $b->open(), 'files' => null, 'errors' => (object) array() );
		if ( ! $b->open() ) {
			$out['files']  = (object) $b->files();
			$out['errors'] = (object) $b->syntaxErrors();
		}
		return $out;
	}
}
