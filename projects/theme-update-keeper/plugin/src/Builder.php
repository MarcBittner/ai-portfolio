<?php
declare(strict_types=1);

namespace ThemeKeeper;

/** Writes the child theme for a plan and a person's choices. */
final class Builder {
	/** @var array<string,?string> */
	public readonly array $chosen;

	/** @param array<string,string> $choices edit id => option id */
	public function __construct( private Planner $plan, array $choices, private string $parent = 'harbor', private string $name = 'Harbor Child' ) {
		$chosen = array();
		foreach ( $plan->edits() as $e ) {
			$pick = $choices[ $e['id'] ] ?? $e['chosen'];
			if ( null !== $pick && ! in_array( $pick, array_column( $e['options'], 'id' ), true ) ) {
				throw new \InvalidArgumentException( "“{$pick}” is not a choice for {$e['id']}." );
			}
			$chosen[ $e['id'] ] = $pick;
		}
		if ( array_diff_key( $choices, $chosen ) ) {
			throw new \InvalidArgumentException( 'A choice names an edit that does not exist.' );
		}
		$this->chosen = $chosen;
	}

	/** @return list<string> edits nobody has decided yet */
	public function open(): array {
		return array_keys( array_filter( $this->chosen, static fn( $c ) => null === $c ) );
	}

	/** @return array<string,string> */
	public function files(): array {
		if ( $this->open() ) {
			throw new \LogicException( 'Decide first: ' . implode( ', ', $this->open() ) );
		}
		$css    = '';
		$code   = array();
		$out    = array();
		$pick   = array();
		$needed = array();
		foreach ( $this->plan->edits() as $e ) {
			$c = $this->chosen[ $e['id'] ];
			if ( isset( $e['region'] ) ) {
				$pick[ $e['file'] ][ $e['region'] ] = in_array( $c, array( 'mine', 'both' ), true ) ? $c : 'theirs';
				if ( 'override' === $c ) {
					// Two inserts at one spot: the author's lines stay, ours follow.
					$pick[ $e['file'] ][ $e['region'] ] = null !== $this->plan->merges[ $e['file'] ]->regions[ $e['region'] ]['both'] ? 'both' : 'mine';
				}
				if ( in_array( $c, array( 'mine', 'both', 'override' ), true ) ) {
					$needed[ $e['file'] ] = true;
				}
			}
			if ( 'drop' === $c || 'theirs' === $c ) {
				continue;
			}
			if ( isset( $e['block'] ) ) {
				$css .= "\n" . $this->addresses( $e['block'] ) . "\n";
			} elseif ( isset( $e['css'] ) ) {
				$css .= $this->rule( $e['css'], str_starts_with( (string) $c, 'to:' ) ? substr( (string) $c, 3 ) : $e['css']['selector'] );
			} elseif ( 'copy' === $c ) {
				$out[ $e['file'] ] = $this->plan->live[ $e['file'] ];
			} elseif ( in_array( $c, array( 'functions', 'pluggable' ), true ) ) {
				$code[] = "// {$e['title']}.\n" . $e['code'];
			} elseif ( 'rehook' === $c ) {
				$code[] = self::rehook( $e );
			} elseif ( 'hook' === $c ) {
				$block  = implode( "\n", array_map( 'rtrim', explode( "\n", $e['code'] ) ) );
				$code[] = "// From {$e['file']}.\nadd_action( '{$e['hook']}', function () {\n" . ( $e['php'] ? $block : "\t?>\n$block\n\t<?php" ) . "\n} );";
			}
		}
		foreach ( array_keys( $needed ) as $f ) {
			$out[ $f ] = $this->plan->merges[ $f ]->text( $pick[ $f ] );
		}
		if ( $this->plan->live && ! preg_grep( '/\.liquid$/', array_keys( $this->plan->live ), PREG_GREP_INVERT ) ) {
			return $out; // Shopify: there is no child theme to write a header for.
		}
		$out['style.css']     = "/*\nTheme Name: {$this->name}\nTemplate: {$this->parent}\nVersion: 1.0\n*/\n" . $css;
		$out['functions.php'] = "<?php\n" . implode( "\n\n", array_filter( array( $this->styles(), ...$code ) ) ) . "\n";
		ksort( $out );
		return $out;
	}

	/** @param array{media:string,selector:string,prop:string,value:string} $d */
	private function rule( array $d, string $selector ): string {
		$rule = "$selector {\n  {$d['prop']}: {$this->addresses( $d['value'] )};\n}\n";
		return "\n" . ( '' !== $d['media'] ? $d['media'] . " {\n$rule" . str_repeat( '}', substr_count( $d['media'], ' { ' ) + 1 ) . "\n" : $rule );
	}

	/** A relative address starts at the stylesheet it stands in, and that is in another folder now. */
	private function addresses( string $css ): string {
		return preg_replace( '~\burl\(\s*([\'"]?)(?![\'"/#]|[a-z][a-z0-9+.-]*:)(?:\./)?~i', "url(\$1../{$this->parent}/", $css ) ?? $css;
	}

	/** @param array<string,mixed> $e */
	private static function rehook( array $e ): string {
		$h    = $e['hooked'];
		$name = 'child_' . $e['function'];
		$code = preg_replace( '/\bfunction\s+' . preg_quote( $e['function'], '/' ) . '\b/', "function $name", $e['code'], 1 );
		$drop = 'add_action' === $h['add'] ? 'remove_action' : 'remove_filter';
		// remove_action takes a priority but not the number of arguments.
		$priority = preg_match( '/^,\s*(\d+)/', $h['rest'], $m ) ? ", {$m[1]}" : '';
		return "// {$e['title']}. The parent's version is unhooked once the parent has loaded.\n$code\n"
			. "add_action( 'after_setup_theme', function () {\n\t$drop( '{$h['hook']}', '{$e['function']}'$priority );\n"
			. "\t{$h['add']}( '{$h['hook']}', '$name'{$h['rest']} );\n}, 0 );";
	}

	/** A parent that asks for get_stylesheet_uri() loads the child's stylesheet and never its own. */
	private function styles(): string {
		$parent = str_contains( $this->plan->new['functions.php'] ?? '', 'get_stylesheet_uri' );
		return $parent
			? "// The parent enqueues get_stylesheet_uri(), which is this child's file now. Load the parent's own file before it.\n"
				. "add_action( 'wp_enqueue_scripts', function () {\n\twp_enqueue_style( 'parent-style', get_template_directory_uri() . '/style.css', array(), wp_get_theme( get_template() )->get( 'Version' ) );\n}, 5 );"
			: "// Not known which stylesheet the parent loads, so both are asked for, the child's last.\n"
				. "add_action( 'wp_enqueue_scripts', function () {\n\twp_enqueue_style( 'parent-style', get_template_directory_uri() . '/style.css', array(), wp_get_theme( get_template() )->get( 'Version' ) );\n}, 5 );\n"
				. "add_action( 'wp_enqueue_scripts', function () {\n\twp_enqueue_style( 'child-style', get_stylesheet_uri(), array(), wp_get_theme()->get( 'Version' ) );\n}, 20 );";
	}

	/** @return array<string,string> file => first syntax error */
	public function syntaxErrors(): array {
		$out = array();
		foreach ( $this->files() as $f => $text ) {
			$e = str_ends_with( $f, '.php' ) ? Php::error( $text ) : ( str_ends_with( $f, '.liquid' ) ? Liquid::error( $text ) : null );
			if ( null !== $e ) {
				$out[ $f ] = $e;
			}
		}
		return $out;
	}
}
