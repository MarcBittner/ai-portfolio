<?php
declare(strict_types=1);

namespace ThemeKeeper;

/**
 * Finds every edit made straight in a theme and says where it can live so that the next update does not delete it.
 *
 * An edit has an id, the file, a short title, the text before and after, the place that was chosen (null when a person
 * has to decide), the options a person has, and a note that says why.
 */
final class Planner {
	/** @var list<array<string,mixed>> */
	private array $edits = array();

	/** @var array<string,Merge> */
	public array $merges = array();

	/** @var array<string,int> */
	private array $count = array();

	/**
	 * @param array<string,string> $shipped the old version as its author published it
	 * @param array<string,string> $live    the same version as it runs today, with edits
	 * @param array<string,string> $new     the new version
	 */
	public function __construct( public readonly array $shipped, public readonly array $live, public readonly array $new ) {
		$files = array_keys( $live + $shipped );
		usort( $files, static fn( $a, $b ) => array( self::rank( $a ), $a ) <=> array( self::rank( $b ), $b ) );
		foreach ( $files as $f ) {
			$old  = $shipped[ $f ] ?? '';
			$mine = $live[ $f ] ?? '';
			if ( Merge::split( $old ) === Merge::split( $mine ) ) {
				continue;
			}
			if ( ! isset( $live[ $f ] ) ) {
				$this->add( $f, array( 'title' => 'The file was deleted', 'before' => $old, 'after' => '', 'chosen' => 'drop', 'place' => 'drop',
					'options' => array( self::drop() ), 'note' => 'A child theme cannot delete a file of its parent. The file comes back with the update.' ) );
			} elseif ( ! isset( $shipped[ $f ] ) ) {
				$this->add( $f, self::placed( 'copy', 'Copy the file', array( 'title' => 'A new file', 'before' => '', 'after' => $mine,
					'note' => 'The author never shipped this file, so it moves as it is.' ) ) );
			} elseif ( 'style.css' === $f ) {
				$this->css( $old, $mine, $new[ $f ] ?? '' );
			} elseif ( 'functions.php' === $f ) {
				$this->functions( $old, $mine, $new[ $f ] ?? '' );
			} else {
				$this->template( $f, $old, $mine, $new[ $f ] ?? null );
			}
		}
	}

	private static function rank( string $f ): int {
		return array( 'style.css' => 0, 'functions.php' => 1 )[ $f ] ?? 2;
	}

	/** @return list<array<string,mixed>> */
	public function edits(): array {
		return $this->edits;
	}

	/** @param array<string,mixed> $e */
	private function add( string $file, array $e ): void {
		$n = $this->count[ $file ] ?? 0;

		$this->count[ $file ] = $n + 1;
		$this->edits[]        = array( 'id' => "$file#$n", 'file' => $file ) + $e + array( 'hook' => null, 'code' => '' );
	}

	/** @return array{id:string,label:string} */
	private static function drop(): array {
		return array( 'id' => 'drop', 'label' => 'Drop this edit' );
	}

	/**
	 * @param array<string,mixed> $e
	 * @return array<string,mixed>
	 */
	private static function placed( string $place, string $label, array $e ): array {
		return $e + array( 'chosen' => $place, 'place' => $place, 'options' => array( array( 'id' => $place, 'label' => $label ), self::drop() ) );
	}

	/* ---------- style.css ---------- */

	private function css( string $old, string $mine, string $new ): void {
		list( $old_whole, $o ) = Css::whole( Css::read( $old ) );
		list( $whole, $m )     = Css::whole( Css::read( $mine ) );
		list( $new_whole, $n ) = Css::whole( Css::read( $new ) );

		$selectors = array();
		$had       = array();
		foreach ( $n as $d ) {
			$selectors[ $d['media'] . '|' . $d['selector'] ] = true;
		}
		foreach ( $o as $d ) {
			$had[ $d['media'] . '|' . $d['selector'] ] = true;
		}
		foreach ( $m as $k => $d ) {
			if ( isset( $o[ $k ] ) && $o[ $k ]['value'] === $d['value'] ) {
				continue;
			}
			$at   = ( $d['media'] ? str_replace( ' { ', ' ', $d['media'] ) . ' ' : '' ) . $d['selector'];
			$base = array(
				'title'  => "$at, {$d['prop']}",
				'before' => isset( $o[ $k ] ) ? "$at { {$d['prop']}: {$o[$k]['value']}; }" : '',
				'after'  => "$at { {$d['prop']}: {$d['value']}; }",
				'css'    => $d,
			);
			$rule = $d['media'] . '|' . $d['selector'];
			if ( isset( $n[ $k ] ) && $n[ $k ]['value'] === $d['value'] ) {
				$this->add( 'style.css', self::already( $base ) );
			} elseif ( isset( $selectors[ $rule ] ) || ! isset( $had[ $rule ] ) ) {
				$also = isset( $n[ $k ], $o[ $k ] ) && $n[ $k ]['value'] !== $o[ $k ]['value'];
				$this->add( 'style.css', self::placed( 'css', 'Child stylesheet', $base + array(
					'note' => $also
						? "The author also changed this value, to {$n[$k]['value']}. The child stylesheet loads later, so yours wins."
						: 'The child stylesheet loads after the parent, so this value wins.',
				) ) );
			} else {
				$options = array();
				foreach ( Css::successors( $o, $n, $d['media'], $d['selector'] ) as $s ) {
					$options[] = array( 'id' => 'to:' . $s['selector'], 'label' => "Move it to {$s['selector']}",
						'why' => "{$s['same']} of the {$s['of']} declarations of {$d['selector']} are in {$s['selector']} now." );
				}
				$options[] = self::drop();
				$this->add( 'style.css', $base + array( 'chosen' => null, 'place' => 'css', 'options' => $options,
					'note' => "The new version has no {$d['selector']}. Copied as it is, the rule would match nothing and nobody would get an error." ) );
			}
		}
		foreach ( $o as $k => $d ) {
			if ( ! isset( $m[ $k ] ) && isset( $n[ $k ] ) ) {
				$this->add( 'style.css', array(
					'title' => "{$d['selector']}, {$d['prop']} removed", 'before' => "{$d['selector']} { {$d['prop']}: {$d['value']}; }", 'after' => '',
					'css' => array( 'value' => 'unset' ) + $d, 'chosen' => null, 'place' => 'css',
					'options' => array( array( 'id' => 'css', 'label' => 'Set it to unset' ), self::drop() ),
					'note' => 'A child stylesheet can overrule a value but not remove it. Unset comes closest: check how it looks.',
				) );
			}
		}
		foreach ( $whole as $name => $text ) {
			if ( ( $old_whole[ $name ] ?? null ) === $text ) {
				continue;
			}
			$e = array( 'title' => $name, 'before' => $old_whole[ $name ] ?? '', 'after' => $text, 'block' => $text );
			$this->add( 'style.css', ( $new_whole[ $name ] ?? null ) === $text ? self::already( $e ) : self::placed( 'css', 'Child stylesheet', $e + array(
				'note' => 'A rule like this counts only as a whole, so all of it moves. The child stylesheet loads after the parent, so this one wins.'
					. ( isset( $old_whole[ $name ], $new_whole[ $name ] ) && $old_whole[ $name ] !== $new_whole[ $name ] ? ' The author changed it too, so read both.' : '' ),
			) ) );
		}
		foreach ( array_intersect_key( array_diff_key( $old_whole, $whole ), $new_whole ) as $name => $text ) {
			$this->add( 'style.css', array( 'title' => "$name removed", 'before' => $text, 'after' => '', 'chosen' => null, 'place' => 'drop',
				'options' => array( array( 'id' => 'drop', 'label' => 'Let it come back' ) ), 'note' => 'The update brings this rule back, and a child stylesheet cannot delete it.' ) );
		}
		if ( ! isset( $this->count['style.css'] ) && Merge::split( $old ) !== Merge::split( $mine ) ) {
			$this->add( 'style.css', array( 'title' => 'Comments or spacing only', 'before' => '', 'after' => '', 'chosen' => 'drop', 'place' => 'drop',
				'options' => array( self::drop() ), 'note' => 'No value that takes effect was changed, so there is nothing to move.' ) );
		}
	}

	/**
	 * @param array<string,mixed> $e
	 * @return array<string,mixed>
	 */
	private static function already( array $e ): array {
		return $e + array( 'chosen' => 'drop', 'place' => 'already', 'options' => array( self::drop() ),
			'note' => 'The new version already has exactly this change.' );
	}

	/* ---------- functions.php ---------- */

	private function functions( string $old, string $mine, string $new ): void {
		$was  = Php::functions( $old );
		$now  = Php::functions( $mine );
		$next = Php::functions( $new );
		$seen = array();
		foreach ( Php::statements( $old ) as $s ) {
			$seen[ Php::normal( $s['text'] ) ] = true;
		}
		foreach ( $now as $name => $f ) {
			if ( ! isset( $was[ $name ] ) || Php::normal( $was[ $name ]['text'] ) === Php::normal( $f['text'] ) ) {
				continue;
			}
			$this->add( 'functions.php', $this->changed_function( $name, $was[ $name ]['text'], $f['text'], $next[ $name ] ?? null, $new ) );
		}
		$group = array();
		$flush = function () use ( &$group ): void {
			if ( ! $group ) {
				return;
			}
			$code  = implode( "\n", array_column( $group, 'text' ) );
			$names = array_filter( array_column( $group, 'name' ) );
			$this->add( 'functions.php', self::placed( 'functions', 'Child functions.php', array(
				'title' => $names ? 'New function ' . implode( ', ', $names ) : 'New code', 'before' => '', 'after' => $code, 'code' => $code,
				'note'  => 'The child theme loads its own functions.php before the parent, so added code can live there.',
			) ) );
			$group = array();
		};
		$new_seen = array();
		$taken    = array(); // Names the new version declares without asking whether they exist.
		foreach ( Php::statements( $new ) as $s ) {
			$n              = Php::normal( $s['text'] );
			$new_seen[ $n ] = true;
			if ( ! str_starts_with( $n, 'if' ) ) {
				array_push( $taken, ...Php::classes( $s['text'] ), ...array_filter( array( $s['name'] ) ) );
			}
		}
		foreach ( Php::statements( $mine ) as $s ) {
			$n = Php::normal( $s['text'] );
			if ( isset( $seen[ $n ] ) || isset( $new_seen[ $n ] ) || ( null !== $s['name'] && isset( $was[ $s['name'] ] ) ) || self::guards_known( $s['text'], $was ) ) {
				$flush();
				continue;
			}
			$twice = array_intersect( array( ...Php::classes( $s['text'] ), ...array_keys( Php::functions( "<?php\n" . $s['text'] ) ) ), $taken );
			if ( $twice ) {
				$flush();
				$name = implode( ', ', $twice );
				$this->add( 'functions.php', array( 'title' => "$name clashes with the new version", 'before' => '', 'after' => $s['text'], 'chosen' => null,
					'place' => 'drop', 'options' => array( self::drop() ),
					'note' => "The new version declares $name itself. A second one in a child theme would stop PHP. Give yours another name, or extend the author's, by hand." ) );
				continue;
			}
			$group[] = $s;
		}
		$flush();
		$live    = array();
		$classes = Php::classes( preg_replace( '/^\s*<\?php/', '', $mine ) ?? '' );
		foreach ( Php::statements( $mine ) as $s ) {
			$live[ Php::normal( $s['text'] ) ] = true;
		}
		foreach ( Php::statements( $old ) as $s ) {
			$n = Php::normal( $s['text'] );
			if ( isset( $live[ $n ] ) || ( null !== $s['name'] && isset( $now[ $s['name'] ] ) ) || self::guards_known( $s['text'], $now )
				|| array_intersect( Php::classes( $s['text'] ), $classes ) ) {
				continue;
			}
			$this->add( 'functions.php', array( 'title' => null !== $s['name'] ? "Function {$s['name']} was removed" : 'Code was removed', 'before' => $s['text'],
				'after' => '', 'chosen' => null, 'place' => 'drop', 'options' => array( array( 'id' => 'drop', 'label' => 'Let it come back' ) ),
				'note' => 'The update brings this back, and a child theme cannot delete it. If it is hooked, unhook it by hand with remove_action.' ) );
		}
	}

	/** @param array<string,mixed> $known */
	private static function guards_known( string $statement, array $known ): bool {
		$in = Php::functions( "<?php\n" . $statement );
		return $in && ! array_diff_key( $in, $known );
	}

	/**
	 * @param ?array{text:string,guarded:bool} $next
	 * @return array<string,mixed>
	 */
	private function changed_function( string $name, string $was, string $now, ?array $next, string $new ): array {
		$e = array( 'title' => "Function $name was changed", 'before' => $was, 'after' => $now, 'code' => $now, 'function' => $name );
		if ( null === $next ) {
			return $e + array( 'chosen' => null, 'place' => 'functions', 'note' => 'The new version no longer has this function. Move it only if your own code still calls it.',
				'options' => array( array( 'id' => 'functions', 'label' => 'Move it anyway' ), self::drop() ) );
		}
		if ( Php::normal( $next['text'] ) === Php::normal( $now ) ) {
			return self::already( $e );
		}
		$also = Php::normal( $next['text'] ) !== Php::normal( $was );
		$warn = $also ? ' The author changed it too, so read both before you keep yours.' : '';
		if ( $next['guarded'] ) {
			return array( 'chosen' => $also ? null : 'pluggable' ) + self::placed( 'pluggable', 'Child functions.php', $e + array(
				'note' => 'The new version checks function_exists first. The child theme loads earlier, so its version is the one that counts.' . $warn ) );
		}
		$hooked = Php::hooked( $new, $name );
		if ( $hooked ) {
			return array( 'chosen' => $also ? null : 'rehook' ) + self::placed( 'rehook', 'Unhook it and hook yours', $e + array( 'hooked' => $hooked,
				'note' => "A child theme can't define $name again: PHP would stop with “Cannot redeclare”. It can unhook the parent's from {$hooked['hook']} and hook its own." . $warn ) );
		}
		return $e + array( 'chosen' => null, 'place' => 'drop', 'options' => array( self::drop() ),
			'note' => "A child theme can't define $name again: PHP would stop with “Cannot redeclare”. The function is not hooked by name either. Ask the author for a filter, or change the code that calls it." );
	}

	/* ---------- templates ---------- */

	private function template( string $f, string $old, string $mine, ?string $new ): void {
		if ( null === $new ) {
			$this->add( $f, array( 'title' => 'The new version has no such file', 'before' => $old, 'after' => $mine, 'chosen' => null, 'place' => 'copy',
				'options' => array( array( 'id' => 'copy', 'label' => 'Keep your file' ), self::drop() ),
				'note' => 'WordPress still finds it in a child theme if the name is part of the template hierarchy. Check whether another file took over.' ) );
			return;
		}
		$merge               = Merge::lines( $old, $mine, $new );
		$this->merges[ $f ] = $merge;
		$loaded              = ! preg_match( '#^(inc|includes|lib|src|classes)/|\.(js|json|css|txt|md)$#', $f );
		foreach ( $merge->regions as $i => $r ) {
			if ( 'stable' === $r['kind'] || 'theirs' === $r['kind'] ) {
				continue;
			}
			$e = array( 'title' => self::title( $r ), 'before' => implode( "\n", $r['base'] ), 'after' => implode( "\n", $r['mine'] ), 'region' => $i, 'line' => $r['base_at'] + 1 );
			if ( 'same' === $r['kind'] ) {
				$this->add( $f, self::already( $e ) );
			} elseif ( ! $loaded ) {
				$this->add( $f, $e + array( 'chosen' => null, 'place' => 'drop', 'options' => array( self::drop() ),
					'note' => 'The parent loads this file itself with require or its own address, so a copy in a child theme is never read. Look for a hook or a filter in it.' ) );
			} else {
				$this->add( $f, $this->region( $f, $r, $e, $new ) );
			}
		}
	}

	/** @param array{base:list<string>,mine:list<string>} $r */
	private static function title( array $r ): string {
		$n = max( count( $r['base'] ), count( $r['mine'] ) );
		$s = 1 === $n ? '' : 's';
		return ! $r['base'] ? "$n line$s added" : ( ! $r['mine'] ? "$n line$s removed" : "$n line$s changed" );
	}

	/**
	 * @param array{kind:string,base:list<string>,mine:list<string>,theirs:list<string>,both:?list<string>,base_at:int,new_at:int} $r
	 * @param array<string,mixed> $e
	 * @return array<string,mixed>
	 */
	private function region( string $f, array $r, array $e, string $new ): array {
		$code   = implode( "\n", $r['mine'] );
		$liquid = str_ends_with( $f, '.liquid' );
		$override = array( 'id' => 'override', 'label' => "Own copy of $f" );
		$frozen   = "Needs a copy of $f in the child theme, built from the new version. Later updates of this one file have to be merged again.";
		if ( $liquid ) {
			$override['label'] = 'Merge it into the new file';
			$frozen            = 'Shopify has no child themes. Put the merged file into an unpublished copy of the new version, preview it there, then publish that copy.';
		}
		if ( ! $r['base'] && ! $liquid ) {
			$lines  = Merge::split( $new );
			$at     = $r['new_at'];
			$around = array_slice( $lines, max( 0, $at - 1 ), count( $r['theirs'] ) + ( $at > 0 ? 2 : 1 ) );
			$hook   = Php::fired( implode( "\n", $around ) )[0] ?? null;
			$php    = Php::inside( implode( "\n", array_slice( Merge::split( $this->shipped[ $f ] ), 0, $r['base_at'] ) ) . "\n" );
			$needs  = Php::outside_variables( ( $php ? "<?php\n" : '' ) . $code );
			$alone  = Php::stands_alone( $code, $php );
			if ( null !== $hook && ! $needs && $alone ) {
				$fires = 0;
				foreach ( $this->new as $text ) {
					$fires += count( array_keys( Php::fired( $text ), $hook, true ) );
				}
				$news = $r['theirs'] && in_array( $hook, Php::fired( implode( "\n", $r['theirs'] ) ), true );
				$note = $news ? "The new version adds the hook $hook at this spot." : "The template fires the hook $hook at this spot.";
				$note .= $fires > 1 ? " It fires in $fires places of the theme, so check that the block is right in all of them." : ' No template has to be copied.';
				return $e + array( 'hook' => $hook, 'code' => $code, 'php' => $php, 'chosen' => 'hook', 'place' => 'hook', 'note' => $note,
					'options' => array( array( 'id' => 'hook', 'label' => "Hook $hook" ), $override, self::drop() ) );
			}
			if ( null !== $hook && ! $alone ) {
				$frozen = "The hook $hook is right here, but these lines are only part of a PHP block. " . $frozen;
			} elseif ( null !== $hook ) {
				$frozen = "The hook $hook is right here, but the block reads " . implode( ', ', $needs ) . ', which only exists inside the template. ' . $frozen;
			}
		}
		if ( 'conflict' !== $r['kind'] || ! $r['base'] ) {
			return $e + array( 'chosen' => 'override', 'place' => 'override', 'options' => array( $override, self::drop() ), 'note' => $frozen );
		}
		$options = array();
		if ( null !== $r['both'] ) {
			$options[] = array( 'id' => 'both', 'label' => 'Combine both changes', 'preview' => implode( "\n", $r['both'] ) );
		}
		$options[] = array( 'id' => 'mine', 'label' => 'Keep our lines', 'preview' => $code );
		$options[] = array( 'id' => 'theirs', 'label' => "Take the author's lines", 'preview' => implode( "\n", $r['theirs'] ) );
		return $e + array( 'chosen' => null, 'place' => 'override', 'options' => $options, 'theirs' => implode( "\n", $r['theirs'] ),
			'note' => 'You and the author changed the same lines. Keeping ours also keeps whatever the author fixed here.' );
	}
}
