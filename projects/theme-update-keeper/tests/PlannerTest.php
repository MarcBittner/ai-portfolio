<?php
declare(strict_types=1);

use PHPUnit\Framework\TestCase;
use ThemeKeeper\Builder;
use ThemeKeeper\Planner;

final class PlannerTest extends TestCase {
	/** @return array<string,mixed> */
	private static function one( string $file, string $shipped, string $live, string $new ): array {
		$edits = ( new Planner( array( $file => $shipped ), array( $file => $live ), array( $file => $new ) ) )->edits();
		self::assertCount( 1, $edits, json_encode( $edits ) ?: '' );
		return $edits[0];
	}

	public function test_a_changed_css_value_goes_to_the_child_stylesheet_and_wins(): void {
		$e = self::one( 'style.css', ':root { --a: 1px; }', ':root { --a: 2px; }', ':root { --a: 3px; }' );
		self::assertSame( 'css', $e['place'] );
		self::assertStringContainsString( 'also changed', $e['note'] );
	}

	public function test_a_selector_the_new_version_renamed_needs_a_decision(): void {
		$e = self::one(
			'style.css',
			'.btn { color: red; border: 0; border-radius: 2px; } .x { margin: 0; }',
			'.btn { color: red; border: 0; border-radius: 9px; } .x { margin: 0; }',
			'.x { margin: 0; } .button { color: red; border: 0; border-radius: 2px; }'
		);
		self::assertNull( $e['chosen'] );
		self::assertSame( array( 'to:.button', 'drop' ), array_column( $e['options'], 'id' ) );
	}

	public function test_css_inside_a_media_query_stays_inside_it(): void {
		$s = '@media (max-width: 600px) { .a { color: red; } }';
		$p = new Planner( array( 'style.css' => $s ), array( 'style.css' => str_replace( 'red', 'blue', $s ) ), array( 'style.css' => $s ) );
		$c = ( new Builder( $p, array() ) )->files()['style.css'];
		self::assertMatchesRegularExpression( '/@media \(max-width: 600px\) \{\s*\.a \{\s*color: blue;\s*\}\s*\}/', $c );
	}

	public function test_a_new_function_with_its_hook_is_one_edit_for_functions_php(): void {
		$s = "<?php\nfunction a() { return 1; }\n";
		$e = self::one( 'functions.php', $s, $s . "function mine() { return 2; }\nadd_filter( 'x', 'mine' );\n", $s );
		self::assertSame( 'functions', $e['place'] );
		self::assertStringContainsString( "add_filter( 'x', 'mine' );", $e['code'] );
	}

	public function test_a_changed_function_moves_only_if_the_new_version_lets_a_child_replace_it(): void {
		$s = "<?php\nfunction a() { return 1; }\n";
		$l = "<?php\nfunction a() { return 2; }\n";
		$n = "<?php\nif ( ! function_exists( 'a' ) ) {\n\tfunction a() { return 1; }\n}\n";
		self::assertSame( 'pluggable', self::one( 'functions.php', $s, $l, $n )['place'] );
		$e = self::one( 'functions.php', $s, $l, $s );
		self::assertNull( $e['chosen'] );
		self::assertStringContainsString( 'redeclare', $e['note'] );
	}

	public function test_a_hooked_function_that_cannot_be_replaced_is_unhooked_and_hooked_again(): void {
		$s = "<?php\nfunction a() { echo 1; }\nadd_action( 'init', 'a', 20 );\n";
		$l = str_replace( 'echo 1', 'echo 2', $s );
		$e = self::one( 'functions.php', $s, $l, $s );
		self::assertSame( 'rehook', $e['place'] );
		$p    = new Planner( array( 'functions.php' => $s ), array( 'functions.php' => $l ), array( 'functions.php' => $s ) );
		$code = ( new Builder( $p, array() ) )->files()['functions.php'];
		self::assertStringContainsString( "remove_action( 'init', 'a', 20 );", $code );
		self::assertStringContainsString( "add_action( 'init', 'child_a', 20 );", $code );
		self::assertStringContainsString( 'function child_a()', $code );
	}

	public function test_an_insert_next_to_a_hook_uses_the_hook(): void {
		$s = "<body>\n<?php wp_body_open(); ?>\n<main>\n";
		$l = "<body>\n<?php wp_body_open(); ?>\n<p>Hi</p>\n<main>\n";
		$e = self::one( 'header.php', $s, $l, $s );
		self::assertSame( array( 'hook', 'wp_body_open' ), array( $e['place'], $e['hook'] ) );
	}

	public function test_a_hook_that_only_the_new_version_has_is_found(): void {
		$s = "<h2>T</h2>\n<p>P</p>\n";
		$e = self::one( 'card.php', $s, "<h2>T</h2>\n<i>me</i>\n<p>P</p>\n", "<h2>T</h2>\n<?php do_action( 'after_t' ); ?>\n<p>P</p>\n" );
		self::assertSame( array( 'hook', 'after_t' ), array( $e['place'], $e['hook'] ) );
	}

	public function test_a_block_that_reads_a_local_variable_cannot_leave_its_template(): void {
		$s = "<?php wp_body_open(); ?>\n<main>\n";
		$l = "<?php wp_body_open(); ?>\n<p><?php echo \$label; ?></p>\n<main>\n";
		$e = self::one( 'header.php', $s, $l, $s );
		self::assertSame( 'override', $e['place'] );
		self::assertStringContainsString( '$label', $e['note'] );
	}

	public function test_an_override_is_the_new_file_with_the_edit_and_not_the_old_edited_file(): void {
		$s = array( 'footer.php' => "<p>a</p>\n<p>old hole</p>\n" );
		$l = array( 'footer.php' => "<p>mine</p>\n<p>old hole</p>\n" );
		$n = array( 'footer.php' => "<p>a</p>\n<p>fixed</p>\n" );
		$f = ( new Builder( new Planner( $s, $l, $n ), array() ) )->files();
		self::assertSame( "<p>mine</p>\n<p>fixed</p>\n", $f['footer.php'] );
	}

	public function test_an_edit_that_went_to_a_hook_is_not_printed_twice_by_an_override(): void {
		$s = array( 'header.php' => "<?php wp_body_open(); ?>\n<main>\n<p>a</p>\n" );
		$l = array( 'header.php' => "<?php wp_body_open(); ?>\n<b>bar</b>\n<main>\n<p>mine</p>\n" );
		$f = ( new Builder( new Planner( $s, $l, $s ), array() ) )->files();
		self::assertStringContainsString( '<b>bar</b>', $f['functions.php'] );
		self::assertSame( "<?php wp_body_open(); ?>\n<main>\n<p>mine</p>\n", $f['header.php'] );
	}

	public function test_a_file_loaded_with_require_cannot_be_replaced(): void {
		$e = self::one( 'inc/setup.php', "<?php\n\$a = 1;\n", "<?php\n\$a = 2;\n", "<?php\n\$a = 1;\n" );
		self::assertNull( $e['chosen'] );
		self::assertStringContainsString( 'require', $e['note'] );
	}

	public function test_an_edit_the_author_also_made_needs_nothing(): void {
		self::assertSame( 'already', self::one( 'footer.php', "a\n", "b\n", "b\n" )['place'] );
	}

	public function test_a_wrong_choice_is_refused(): void {
		$s = array( 'footer.php' => "a\n" );
		$p = new Planner( $s, array( 'footer.php' => "b\n" ), $s );
		$this->expectException( InvalidArgumentException::class );
		new Builder( $p, array( 'footer.php#0' => 'nonsense' ) );
	}
}
