{
  description = "The compiled flight software, from one pinned compiler";

  # The package set as Nix publishes it, one fixed release.
  inputs.nixpkgs.url = "https://releases.nixos.org/nixos/24.11/nixos-24.11.719113.50ab793786d9/nixexprs.tar.xz";

  outputs = { self, nixpkgs }:
    let
      each = f: nixpkgs.lib.genAttrs [ "x86_64-linux" "aarch64-linux" ] (system: f nixpkgs.legacyPackages.${system});
    in
    {
      packages = each (pkgs: {
        default = pkgs.stdenvNoCC.mkDerivation {
          name = "landing-flight-software";
          src = pkgs.lib.fileset.toSource {
            root = ./.;
            fileset = pkgs.lib.fileset.unions [ ./cpp ./scripts ./src/silentsensor/static/data ];
          };
          nativeBuildInputs = [ pkgs.nodejs_22 pkgs.llvmPackages_18.clang-unwrapped pkgs.lld_18 ];
          CLANG_HEADERS = "${pkgs.llvmPackages_18.clang-unwrapped.lib}/lib/clang/18";
          buildPhase = "node scripts/build.mjs --out $out";
          dontInstall = true;
          dontFixup = true;
        };
      });
    };
}
