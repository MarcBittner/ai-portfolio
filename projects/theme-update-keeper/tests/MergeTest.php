<?php
declare(strict_types=1);

use PHPUnit\Framework\TestCase;
use ThemeKeeper\Merge;

/** Expected results were written out by hand from the three small texts. */
final class MergeTest extends TestCase {
	/** @param array<int,string> $choice */
	private static function text( string $base, string $mine, string $theirs, array $choice = array() ): string {
		return Merge::lines( $base, $mine, $theirs )->text( $choice );
	}

	public function test_changes_in_different_lines_are_both_kept(): void {
		self::assertSame( "A\nb\nC\n", self::text( "a\nb\nc\n", "A\nb\nc\n", "a\nb\nC\n" ) );
	}

	public function test_changes_in_neighbouring_lines_are_both_kept(): void {
		self::assertSame( "A\nB\n", self::text( "a\nb\n", "A\nb\n", "a\nB\n" ) );
	}

	public function test_same_change_on_both_sides_is_no_conflict(): void {
		$m = Merge::lines( "a\nb\n", "a\nX\n", "a\nX\n" );
		self::assertSame( 'same', $m->regions[1]['kind'] );
		self::assertSame( "a\nX\n", $m->text() );
	}

	public function test_one_line_changed_twice_is_a_conflict_that_can_be_combined_word_by_word(): void {
		$m = Merge::lines( "value=1 label=old\n", "value=1 label=mine\n", "value=2 label=old\n" );
		self::assertSame( array( 'conflict' ), array_column( $m->regions, 'kind' ) );
		self::assertSame( "value=2 label=mine\n", $m->text( array( 0 => 'both' ) ) );
		self::assertSame( "value=1 label=mine\n", $m->text( array( 0 => 'mine' ) ) );
		self::assertSame( "value=2 label=old\n", $m->text( array( 0 => 'theirs' ) ) );
	}

	public function test_the_same_word_changed_twice_cannot_be_combined(): void {
		$m = Merge::lines( "size 10\n", "size 12\n", "size 14\n" );
		self::assertNull( $m->regions[0]['both'] );
	}

	public function test_an_open_conflict_stops_the_merge(): void {
		$this->expectException( LogicException::class );
		self::text( "a\n", "b\n", "c\n" );
	}

	public function test_deleting_what_the_other_side_changed_is_a_conflict(): void {
		self::assertSame( 'conflict', Merge::lines( "a\nb\nc\n", "a\nc\n", "a\nB\nc\n" )->regions[1]['kind'] );
	}

	public function test_no_edit_gives_the_new_version_and_no_update_gives_the_edit(): void {
		self::assertSame( "x\ny\n", self::text( "a\n", "a\n", "x\ny\n" ) );
		self::assertSame( "x\ny\n", self::text( "a\n", "x\ny\n", "a\n" ) );
		self::assertSame( '', self::text( '', '', '' ) );
	}

	public function test_missing_last_newline_and_windows_line_ends_do_not_count_as_edits(): void {
		self::assertSame( "a\nB\n", self::text( "a\r\nb", "a\nb\n", "a\nB\n" ) );
	}

	public function test_random_edits_that_do_not_touch_always_merge_to_both(): void {
		mt_srand( 7 );
		for ( $i = 0; $i < 60; $i++ ) {
			$base = array();
			$mine = array();
			$new  = array();
			$want = array();
			for ( $n = 0; $n < 40; $n++ ) {
				$who    = mt_rand( 0, 6 );
				$base[] = "line $n";
				$mine[] = 1 === $who ? "mine $n" : "line $n";
				$new[]  = 2 === $who ? "new $n" : "line $n";
				$want[] = 1 === $who ? "mine $n" : ( 2 === $who ? "new $n" : "line $n" );
			}
			self::assertSame( implode( "\n", $want ) . "\n", self::text( implode( "\n", $base ), implode( "\n", $mine ), implode( "\n", $new ) ) );
		}
	}
}
