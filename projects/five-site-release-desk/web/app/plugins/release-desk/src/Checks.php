<?php
namespace FiveSites;

use Composer\Semver\Semver;

final class Checks {

	/** Renders each component a site uses; a Twig error or an inaccessible result fails. */
	public static function templates( array $site, array $files, callable $render ): array {
		$problems = array();
		$html     = '';
		foreach ( $files as $component => $file ) {
			try {
				$out = (string) $render( $file, array( $component => $site[ $component ] ) );
			} catch ( \Throwable $e ) {
				$message    = $e instanceof \Twig\Error\Error ? $e->getRawMessage() . ' Line ' . $e->getTemplateLine() . '.' : 'the template did not render.';
				$problems[] = "$component.twig: $message";
				continue;
			}
			if ( preg_match( '/<img\b(?![^>]*\balt="[^"]+")[^>]*>/', $out ) ) {
				$problems[] = "$component.twig: an image has no alt text.";
			}
			if ( preg_match( '/<a\b[^>]*href=""/', $out ) ) {
				$problems[] = "$component.twig: a link has an empty address.";
			}
			$html .= $out;
		}
		return array( 'problems' => $problems, 'html' => $html );
	}

	/** Maps a sample form entry to the CRM fields and validates what would be sent. */
	public static function crm( array $form, array $map, array $schema ): array {
		$payload = array();
		foreach ( $map as $field => $rule ) {
			if ( ! isset( $form['sample'][ $field ] ) ) {
				continue;
			}
			$value                  = $form['sample'][ $field ];
			$payload[ $rule['to'] ] = $rule['values'][ $value ] ?? $value;
		}
		$problems = array();
		foreach ( $schema as $property => $allowed ) {
			if ( ! isset( $payload[ $property ] ) ) {
				$problems[] = "CRM rejects the entry: required property $property is missing.";
			} elseif ( $allowed && ! in_array( $payload[ $property ], $allowed, true ) ) {
				$problems[] = "CRM rejects the entry: $property does not accept \"{$payload[$property]}\".";
			}
		}
		foreach ( array_column( $form['fields'], 'name' ) as $field ) {
			if ( ! isset( $map[ $field ] ) ) {
				$problems[] = "Field $field is on the form but never reaches the CRM.";
			}
		}
		return $problems;
	}

	/** Follows every redirect source; loops and chains of two or more hops fail. */
	public static function redirects( array $rules, array $pages ): array {
		$problems = array();
		foreach ( array_keys( $rules ) as $from ) {
			$path = $from;
			$seen = array();
			while ( isset( $rules[ $path ] ) && ! isset( $seen[ $path ] ) ) {
				$seen[ $path ] = true;
				$path          = $rules[ $path ];
			}
			$trail = implode( ' -> ', array_merge( array_keys( $seen ), array( $path ) ) );
			if ( isset( $seen[ $path ] ) ) {
				$problems[] = "Redirect loop: $trail";
			} elseif ( count( $seen ) > 1 ) {
				$problems[] = 'Redirect chain of ' . count( $seen ) . " hops: $trail";
			} elseif ( ! in_array( $path, $pages, true ) ) {
				$problems[] = "Redirect ends on a missing page: $trail";
			}
		}
		return $problems;
	}

	/** Checks every locked package's constraints against the versions it would be installed with. */
	public static function dependencies( array $lock, array $installed ): array {
		$versions = array();
		foreach ( $lock as $name => $package ) {
			$versions[ $name ] = $package['version'];
		}
		$problems = array();
		foreach ( $installed as $name ) {
			foreach ( $lock[ $name ]['require'] ?? array() as $needs => $constraint ) {
				if ( ! isset( $versions[ $needs ] ) ) {
					$problems[] = "$name needs $needs $constraint, which is not in the lock file.";
				} elseif ( ! Semver::satisfies( $versions[ $needs ], $constraint ) ) {
					$problems[] = "$name needs $needs $constraint, but the lock file has {$versions[$needs]}.";
				}
			}
		}
		return $problems;
	}
}
