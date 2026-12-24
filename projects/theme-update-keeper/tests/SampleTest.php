<?php
declare(strict_types=1);

use PHPUnit\Framework\TestCase;
use ThemeKeeper\Builder;
use ThemeKeeper\Files;
use ThemeKeeper\Planner;

/** The eight edits of the sample theme, each with the place a WordPress developer would give it. */
final class SampleTest extends TestCase {
	private Planner $plan;

	protected function setUp(): void {
		$dir        = dirname( __DIR__ ) . '/sample/';
		$this->plan = new Planner( Files::read( $dir . 'shipped' ), Files::read( $dir . 'live' ), Files::read( $dir . 'new' ) );
	}

	/** @return array<string,string> */
	private static function decided( string $search = 'both' ): array {
		return array( 'style.css#1' => 'to:.button', 'searchform.php#0' => $search );
	}

	public function test_places(): void {
		$got = array();
		foreach ( $this->plan->edits() as $e ) {
			$got[ $e['id'] ] = $e['chosen'] ?? 'decide';
		}
		self::assertSame(
			array(
				'style.css#0'               => 'css',
				'style.css#1'               => 'decide',
				'functions.php#0'           => 'pluggable',
				'functions.php#1'           => 'functions',
				'footer.php#0'              => 'override',
				'header.php#0'              => 'hook',
				'searchform.php#0'          => 'decide',
				'template-parts/card.php#0' => 'hook',
			),
			$got
		);
	}

	public function test_nothing_is_built_while_a_decision_is_open(): void {
		$b = new Builder( $this->plan, array() );
		self::assertSame( array( 'style.css#1', 'searchform.php#0' ), $b->open() );
		$this->expectException( LogicException::class );
		$b->files();
	}

	public function test_the_child_theme_holds_only_what_it_must(): void {
		$b = new Builder( $this->plan, self::decided() );
		$f = $b->files();
		self::assertSame( array( 'footer.php', 'functions.php', 'searchform.php', 'style.css' ), array_keys( $f ) );
		self::assertStringContainsString( 'Template: harbor', $f['style.css'] );
		self::assertMatchesRegularExpression( '/\.button \{\s*border-radius: 22px;/', $f['style.css'] );
		self::assertStringContainsString( 'get_template_directory_uri()', $f['functions.php'] );
		self::assertSame( array(), $b->syntaxErrors() );
	}

	public function test_combining_keeps_the_fix_and_the_placeholder_but_keeping_ours_keeps_the_hole(): void {
		$both = ( new Builder( $this->plan, self::decided() ) )->files()['searchform.php'];
		self::assertStringContainsString( 'esc_attr( get_search_query( false ) )', $both );
		self::assertStringContainsString( 'Search bowls, mugs, vases', $both );
		$mine = ( new Builder( $this->plan, self::decided( 'mine' ) ) )->files()['searchform.php'];
		self::assertStringContainsString( "wp_unslash( \$_GET['s'] )", $mine );
	}

	public function test_dropping_everything_leaves_an_empty_child(): void {
		$drop = array();
		foreach ( $this->plan->edits() as $e ) {
			$drop[ $e['id'] ] = 'searchform.php#0' === $e['id'] ? 'theirs' : 'drop';
		}
		$f = ( new Builder( $this->plan, $drop ) )->files();
		self::assertSame( array( 'functions.php', 'style.css' ), array_keys( $f ) );
		self::assertStringNotContainsString( 'shop_free_delivery_from', $f['functions.php'] );
	}
}
