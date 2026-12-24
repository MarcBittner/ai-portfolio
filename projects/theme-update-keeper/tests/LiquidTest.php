<?php
declare(strict_types=1);

use PHPUnit\Framework\TestCase;
use ThemeKeeper\Builder;
use ThemeKeeper\Liquid;
use ThemeKeeper\Planner;

final class LiquidTest extends TestCase {
	private const FILE = "<h2>{{ product.title }}</h2>\n{% if product.available %}\n<b>Buy</b>\n{% endif %}\n{% schema %}\n{ \"name\": \"Card\" }\n{% endschema %}\n";

	public function test_a_shopify_section_is_merged_and_no_child_theme_is_written(): void {
		$live = str_replace( '<b>Buy</b>', '<b>Add to cart</b>', self::FILE );
		$new  = str_replace( '"Card"', '"Product card"', self::FILE );
		$plan = new Planner( array( 'sections/card.liquid' => self::FILE ), array( 'sections/card.liquid' => $live ), array( 'sections/card.liquid' => $new ) );
		self::assertStringContainsString( 'no child themes', $plan->edits()[0]['note'] );
		$b = new Builder( $plan, array() );
		self::assertSame( array( 'sections/card.liquid' => str_replace( '"Card"', '"Product card"', $live ) ), $b->files() );
		self::assertSame( array(), $b->syntaxErrors() );
	}

	public function test_an_open_tag_and_broken_settings_are_found(): void {
		self::assertNull( Liquid::error( self::FILE ) );
		self::assertSame( 'line 2: if is never closed', Liquid::error( str_replace( "{% endif %}\n", '', self::FILE ) ) );
		self::assertStringContainsString( 'JSON', (string) Liquid::error( str_replace( '"Card" }', '"Card", }', self::FILE ) ) );
		self::assertStringContainsString( 'does not close', (string) Liquid::error( '{% if a %}{% endfor %}' ) );
	}
}
