<?php
declare(strict_types=1);

namespace ThemeKeeper;

final class Files {
	/** @return array<string,string> path inside the folder => text */
	public static function read( string $dir ): array {
		$out = array();
		$dir = rtrim( $dir, '/' );
		foreach ( new \RecursiveIteratorIterator( new \RecursiveDirectoryIterator( $dir, \FilesystemIterator::SKIP_DOTS ) ) as $f ) {
			/** @var \SplFileInfo $f */
			$out[ substr( $f->getPathname(), strlen( $dir ) + 1 ) ] = (string) file_get_contents( $f->getPathname() );
		}
		ksort( $out );
		return $out;
	}
}
