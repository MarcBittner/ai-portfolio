<?php
declare(strict_types=1);

namespace ThemeKeeper;

/** The sample shop: its three theme versions and what to look for on the running site after each edit. */
final class Sample {
	/** Typed into the search box by the check. Harmless, and only visible as an element when the box prints it raw. */
	public const PROBE = '"><i class="probe">';

	private static ?Planner $plan = null;

	public static function dir(): string {
		return is_dir( dirname( __DIR__ ) . '/sample' ) ? dirname( __DIR__ ) . '/sample' : dirname( __DIR__, 2 ) . '/sample';
	}

	public static function plan(): Planner {
		return self::$plan ??= new Planner( Files::read( self::dir() . '/shipped' ), Files::read( self::dir() . '/live' ), Files::read( self::dir() . '/new' ) );
	}

	/** @return array<string,array{name:string,looks_for:string,test:callable(string,string):bool}> edit id => test on page and stylesheets */
	public static function looks(): array {
		$has = static fn( string $needle ): callable => static fn( string $html, string $css ): bool => str_contains( $html, $needle );
		return array(
			'style.css#0'               => array( 'name' => 'Brand colour', 'looks_for' => 'the last --accent the page loads is #b4532a', 'test' => static fn( $html, $css ) => '#b4532a' === self::effective( $css, ':root', '--accent' ) ),
			'style.css#1'               => array( 'name' => 'Round buttons', 'looks_for' => 'the class of the basket button has a radius of 22px', 'test' => static fn( $html, $css ) => '22px' === self::button_radius( $html, $css ) ),
			'functions.php#0'           => array( 'name' => 'Six products on a page', 'looks_for' => 'six products on the page', 'test' => static fn( $html, $css ) => 6 === substr_count( $html, '<article class="card">' ) ),
			'functions.php#1'           => array( 'name' => 'Free delivery limit', 'looks_for' => 'the text “from $60”', 'test' => $has( 'from $60' ) ),
			'footer.php#0'              => array( 'name' => 'Opening days in the footer', 'looks_for' => 'the opening days in the footer', 'test' => $has( 'Studio shop open Thursday to Saturday' ) ),
			'header.php#0'              => array( 'name' => 'Delivery bar on top', 'looks_for' => 'the delivery bar above the header', 'test' => $has( '<p class="notice"' ) ),
			'searchform.php#0'          => array( 'name' => 'Hint in the search box', 'looks_for' => 'the words “Search bowls, mugs, vases”', 'test' => $has( 'placeholder="Search bowls, mugs, vases"' ) ),
			'template-parts/card.php#0' => array( 'name' => 'Maker on each product', 'looks_for' => 'a maker on the product cards', 'test' => $has( 'Thrown by ' ) ),
		);
	}

	/** Later stylesheets and later rules win here, which is right for rules of the same weight, as in this theme. */
	public static function effective( string $css, string $selector, string $prop ): ?string {
		return Css::read( $css )[ "|$selector|$prop" ]['value'] ?? null;
	}

	private static function button_radius( string $html, string $css ): ?string {
		return preg_match( '/<a class="(\w+)" href="#">/', $html, $m ) ? self::effective( $css, '.' . $m[1], 'border-radius' ) : null;
	}

	public static function open_hole( string $html ): bool {
		return str_contains( $html, self::PROBE );
	}
}
