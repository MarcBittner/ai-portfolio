<?php
declare(strict_types=1);

use PHPUnit\Framework\TestCase;

/** Asks a running container. Set SITE_URL, for example http://localhost:8080, or these tests are skipped. */
final class RunningSiteTest extends TestCase {
	private const DECIDED = array( 'style.css#1' => 'to:.button', 'searchform.php#0' => 'both' );

	private string $at = '';

	protected function setUp(): void {
		$this->at = (string) getenv( 'SITE_URL' );
		if ( '' === $this->at ) {
			$this->markTestSkipped( 'SITE_URL is not set.' );
		}
	}

	/** @return array{0:int,1:string,2:string} status, headers, body */
	private function ask( string $path, ?array $body = null ): array {
		$http = array( 'ignore_errors' => true, 'timeout' => 30, 'follow_location' => 0 );
		if ( null !== $body ) {
			$http += array( 'method' => 'POST', 'header' => 'Content-Type: application/json', 'content' => json_encode( $body ) );
		}
		$text = (string) file_get_contents( $this->at . $path, false, stream_context_create( array( 'http' => $http ) ) );
		preg_match( '#^HTTP/\S+ (\d+)#', $http_response_header[0], $m );
		return array( (int) $m[1], strtolower( implode( "\n", $http_response_header ) ), $text );
	}

	/** @return array<string,mixed> */
	private function check( array $choices ): array {
		list( $code, , $text ) = $this->ask( '/wp-json/keeper/v1/check', array( 'build' => true, 'choices' => $choices ) );
		$this->assertSame( 200, $code, $text );
		return json_decode( $text, true )['sites'];
	}

	public function test_a_plain_update_loses_all_eight_edits_and_the_child_theme_keeps_them_with_the_fix(): void {
		$s = $this->check( self::DECIDED );
		$this->assertSame( array( 8, 0, 8 ), array_map( static fn( $x ) => count( array_filter( $x['edits'] ) ), array( $s['today'], $s['update'], $s['child'] ) ) );
		$this->assertSame( array( true, false, false ), array( $s['today']['hole'], $s['update']['hole'], $s['child']['hole'] ) );
	}

	public function test_keeping_our_lines_opens_the_hole_again(): void {
		$s = $this->check( array( 'searchform.php#0' => 'mine' ) + self::DECIDED );
		$this->assertTrue( $s['child']['hole'] );
	}

	public function test_the_download_is_a_zip_that_no_cache_may_keep(): void {
		list( $code, $head, $text ) = $this->ask( '/wp-json/keeper/v1/package', array( 'choices' => self::DECIDED ) );
		$this->assertSame( 200, $code );
		$this->assertStringContainsString( 'cache-control: private, no-store', $head );
		$this->assertStringStartsWith( 'PK', $text );
	}

	public function test_an_open_decision_and_a_wrong_file_are_refused(): void {
		$this->assertSame( 409, $this->ask( '/wp-json/keeper/v1/check', array( 'build' => true, 'choices' => array() ) )[0] );
		$this->assertSame( 422, $this->ask( '/wp-json/keeper/v1/compare', array( 'file' => '../x.php' ) )[0] );
	}

	public function test_the_rest_of_wordpress_is_closed_and_visitor_text_stays_out_of_the_shop(): void {
		foreach ( array( '/wp-login.php', '/wp-admin/', '/xmlrpc.php', '/wp-config.php', '/wp-json/wp/v2/users' ) as $path ) {
			$this->assertSame( 404, $this->ask( $path )[0], $path );
		}
		$this->assertStringNotContainsString( 'visitor-text', $this->ask( '/?keeper_site=today&s=visitor-text' )[2] );
	}
}
