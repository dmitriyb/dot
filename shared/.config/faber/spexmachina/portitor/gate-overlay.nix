# The gate image's extra tools: br, for the bead-closed check and the semantic
# content rule. portitor deploy applies it over portitor's own nixpkgs pin.
#
# Independent of ../../base/overlay.nix (the boxes'): each carries its own br
# version, so a box toolchain bump never rebuilds or swaps the gate. portitor
# deploy stages this file alone, so it imports nothing.

final: prev:

let
  brArch = if prev.stdenv.hostPlatform.isAarch64 then "arm64" else "amd64";
  # The boxes' version: the gate reads the tracker the boxes write. Hashes from the release's checksums.sha256.
  brVersion = "0.7.6";
  brSha256 = {
    "arm64" = "22c27c037ceb9663d2d532c7974b81d2c0efbcdc48995dbff46589a1b31b2fab";
    "amd64" = "56baae2df5e7cc6f6537e05fd5f560192a9d5ceb02659c61b10b9610b45eb3ef";
  };
in
{
  br = final.stdenv.mkDerivation {
    pname = "br";
    version = brVersion;
    src = final.fetchurl {
      url = "https://github.com/Dicklesworthstone/beads_rust/releases/download/v${brVersion}/br-${brVersion}-linux_${brArch}.tar.gz";
      sha256 = brSha256.${brArch};
    };
    sourceRoot = ".";
    nativeBuildInputs = [ final.autoPatchelfHook ];
    # The prebuilt Rust binary needs libgcc_s.so.1 for stack unwinding.
    buildInputs = [ final.stdenv.cc.cc.lib ];
    installPhase = ''install -Dm755 br "$out/bin/br"'';
    meta.description = "beads_rust issue tracker CLI";
  };
}
