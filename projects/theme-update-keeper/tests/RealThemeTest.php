<?php
declare(strict_types=1);

use PHPUnit\Framework\TestCase;
use ThemeKeeper\Builder;
use ThemeKeeper\Liquid;
use ThemeKeeper\Php;
use ThemeKeeper\Planner;

/** Patterns that published themes use and the sample theme does not. */
final class RealThemeTest extends TestCase {
	private static function plan( string $file, string $shipped, string $live, string $new ): Planner {
		return new Planner( array( $file => $shipped ), array( $file => $live ), array( $file => $new ) );
	}

	public function test_a_function_guarded_with_colon_and_endif_can_be_replaced(): void {
		$s = "<?php\nif ( ! function_exists( 'a' ) ) :\n\tfunction a(): int {\n\t\tif ( x() ) :\n\t\t\treturn 1;\n\t\tendif;\n\t\treturn y() ? z() : 3;\n\t}\nendif;\nadd_action( 'init', 'a' );\n";
		$p = self::plan( 'functions.php', $s, str_replace( '3', '4', $s ), $s );
		self::assertSame( array( 'pluggable' ), array_column( $p->edits(), 'place' ) );
		$b = new Builder( $p, array() );
		self::assertSame( array(), $b->syntaxErrors() );
		self::assertStringContainsString( 'z() : 4;', $b->files()['functions.php'] );
	}

	public function test_an_else_branch_and_a_closure_stay_with_their_statement(): void {
		$texts = array_column( Php::statements( "<?php\nif ( a() ) { b(); } else { c(); }\n\$f = function () { d(); };\ne();\n" ), 'text' );
		self::assertSame( array( 'if ( a() ) { b(); } else { c(); }', '$f = function () { d(); };', 'e();' ), $texts );
	}

	public function test_a_bracket_in_a_text_does_not_count_as_code(): void {
		$all = Php::statements( "<?php\nfunction a( \$l ) { q( \"IN (\$l)\" ); c(); }\nb();\n" );
		self::assertSame( array( 'a', null ), array_column( $all, 'name' ) );
		self::assertSame( 'b();', $all[1]['text'] );
	}

	public function test_a_changed_class_is_not_declared_a_second_time(): void {
		$s = "<?php\nclass Menu { public int \$a = 1; }\n";
		$p = self::plan( 'functions.php', $s, str_replace( '1', '2', $s ), $s );
		self::assertNull( $p->edits()[0]['chosen'] );
		self::assertSame( array( 'drop' ), array_column( $p->edits()[0]['options'], 'id' ) );
		self::assertStringContainsString( 'Menu', $p->edits()[0]['note'] );
	}

	public function test_a_new_function_whose_name_the_new_version_took_is_not_declared_twice(): void {
		$s = "<?php\nfunction a() { return 1; }\n";
		$p = self::plan( 'functions.php', $s, $s . "function b() { return 2; }\n", $s . "function b() { return 3; }\n" );
		self::assertNull( $p->edits()[0]['chosen'] );
		self::assertSame( array( 'drop' ), array_column( $p->edits()[0]['options'], 'id' ) );
	}

	public function test_php_lines_added_next_to_a_hook_run_and_are_not_printed(): void {
		$s = "<?php\nget_header();\ndo_action( 'shop_top' );\nget_footer();\n";
		$l = str_replace( "get_footer", "echo 'hi';\nget_footer", $s );
		$f = ( new Builder( self::plan( 'page.php', $s, $l, $s ), array() ) )->files()['functions.php'];
		self::assertMatchesRegularExpression( "/add_action\( 'shop_top', function \(\) \{\s*echo 'hi';\s*\} \);/", $f );
	}

	public function test_half_of_a_php_block_stays_in_its_template(): void {
		$s = "<?php wp_body_open(); ?>\n<main>\n";
		$p = self::plan( 'header.php', $s, "<?php wp_body_open(); ?>\n<?php if ( is_home() ) : ?>\n<main>\n<?php endif; ?>\n", $s );
		self::assertSame( 'override', $p->edits()[0]['place'] );
	}

	public function test_a_variable_passed_in_an_array_counts_as_read(): void {
		self::assertSame( array( '$label' ), Php::outside_variables( "<?php f( array( 'a' => \$label ) ); ?>" ) );
		self::assertSame( array(), Php::outside_variables( "<?php foreach ( g() as \$k => \$v ) { echo \$k, \$v; } ?>" ) );
	}

	public function test_a_file_without_functions_php_gets_both_stylesheets_whatever_the_parent_enqueues(): void {
		$s = 'a { color: red; }';
		$f = ( new Builder( self::plan( 'style.css', $s, 'a { color: blue; }', $s ), array() ) )->files()['functions.php'];
		self::assertStringContainsString( 'get_template_directory_uri()', $f );
		self::assertStringContainsString( 'get_stylesheet_uri()', $f );
	}

	public function test_an_animation_or_a_font_moves_as_a_whole(): void {
		$s = '@keyframes in { from { opacity: 0; } to { opacity: 1; } } @font-face { font-family: A; src: url(a.woff2); } @font-face { font-family: B; src: url(b.woff2); }';
		$p = self::plan( 'style.css', $s, str_replace( array( 'opacity: 0', 'a.woff2' ), array( 'opacity: .5', 'c.woff2' ), $s ), $s );
		$c = ( new Builder( $p, array() ) )->files()['style.css'];
		self::assertCount( 2, $p->edits() );
		self::assertStringContainsString( "@keyframes in {\n  from { opacity: .5; }\n  to { opacity: 1; }\n}", $c );
		self::assertStringContainsString( "@font-face {\n  font-family: A;\n  src: url(../harbor/c.woff2);\n}", $c );
	}

	public function test_a_relative_picture_address_still_points_into_the_parent(): void {
		$s = '@media print { @supports (display: grid) { .a { background: none; } } }';
		$l = str_replace( 'none', 'url("img/a.png"), url(/b.png), url(data:x), url(https://c.example/d.png)', $s );
		$c = ( new Builder( self::plan( 'style.css', $s, $l, $s ), array() ) )->files()['style.css'];
		self::assertStringContainsString( 'url("../harbor/img/a.png"), url(/b.png), url(data:x), url(https://c.example/d.png)', $c );
		self::assertSame( substr_count( $c, '{' ), substr_count( $c, '}' ) );
	}

	public function test_liquid_tags_with_a_percent_sign_and_doc_blocks_are_read(): void {
		self::assertNull( Liquid::error( "{% if width == '50%' %}\na\n{% endif %}\n{% doc %} {% if %} {% enddoc %}" ) );
	}
}
