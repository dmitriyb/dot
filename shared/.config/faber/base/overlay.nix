# faber build overlay for spexmachina development boxes.
# Merged into the PINNED nixpkgs set (see images.yaml: pin -> nixos-25.11, which
# ships Go 1.25.10 — the spexmachina checkout the box COMPILES needs go >= 1.25.0;
# spex itself is no longer built here) as an overlay:
#   final: prev: { <name> = ...; }
# Provides the tools NOT in nixpkgs — proven via `faber validate`:
#   claude-code, br, bv, spex, tracker-merge   (git/openssh/go/gopls/coreutils/bash resolve natively).
#
# The release hashes below are the publishers' own (spex: the v0.4.0 manifest.json; br v0.7.6:
# checksums.sha256; bv v0.29.1: checksums.txt; claude-code round-trips a smoke), one per architecture,
# so the box builds on arm64 and amd64 alike.

final: prev:

let
  # claude-code release arch token (Anthropic naming: arm64 / x64).
  arch = if prev.stdenv.hostPlatform.isAarch64 then "arm64" else "x64";
  platform = "linux-${arch}";   # dockerTools images are glibc, so no "-musl".

  # beads_rust and beads_viewer release arch tokens (their assets use arm64 / amd64).
  brArch = if prev.stdenv.hostPlatform.isAarch64 then "arm64" else "amd64";
  bvArch = brArch;

  # spex release arch token (its assets use arm64 / amd64 — goreleaser naming).
  spexArch = if prev.stdenv.hostPlatform.isAarch64 then "arm64" else "amd64";

  # --- claude-code pin ---------------------------------------------------------
  # Version from https://downloads.claude.ai/claude-code-releases/stable ; the
  # per-platform sha256 is manifest.json .platforms[<platform>].checksum (a real
  # sha256, no npm involved).
  claudeVersion = "2.1.332";
  claudeSha256 = {
    "linux-x64"   = "a2df1f41bb00250992926420d0063f89b127cb81abdd284dbefb80c50ff1d026";
    "linux-arm64" = "50c305fcb8912851ce774429131d94ed6f84edbe3d8d0ed7a59dade5d893acc0";
  };

  # --- spex pin ----------------------------------------------------------------
  # Version + per-arch sha256 come from the release's manifest.json (the .sha256
  # sidecar assets carry the same values). v0.2.0-rc.1 (commit 0b07056) is the
  # first release carrying the .spex/ state dir + ProjectResolver: older
  # binaries pre-flight on spec/.snapshot.json and refuse the migrated repo,
  # which broke the boxes' `spex map context` once PR#355 landed on main.
  spexVersion = "0.4.0";
  spexSha256 = {
    "arm64" = "380fa336e91e2326b57b818e680a2856d506586c0b6782c84d5b8cb8b841c387";
    "amd64" = "19b87aef7c7eb6c6a5ea3332c5abeabd495780e4cb1d5f76192aad66c5448ec4";
  };

  # --- br (beads_rust) pin -----------------------------------------------------
  # Hashes from the release's checksums.sha256; the GNU tarballs, autopatched below.
  brVersion = "0.7.6";
  brSha256 = {
    "arm64" = "22c27c037ceb9663d2d532c7974b81d2c0efbcdc48995dbff46589a1b31b2fab";
    "amd64" = "56baae2df5e7cc6f6537e05fd5f560192a9d5ceb02659c61b10b9610b45eb3ef";
  };

  # --- bv (beads_viewer) pin: triage-graph computes the epic's task graph with it ---
  # Hashes from the release's checksums.txt; a static Go binary (CGO_ENABLED=0), so no autopatchelf.
  bvVersion = "0.29.1";
  bvSha256 = {
    "arm64" = "a070ae2ad47df8607cbe4337820d0fc70b9f24dda3ee5383ff37c1a675a0dde6";
    "amd64" = "08a1098406d8f3ef81ac2b692118a8cc59e8c36b4adcf86b1e3612e27887ca4b";
  };
  # The box's claude: tags the session's telemetry with the step's task input as faber.task, then runs the pinned wrapper.
  # Written without ${ and flush left, so the Nix string is the script byte for byte and the phase3 tests run it as extracted.
  claudeTaskAttr = ''
#!@bash@
t=$FABER_INPUT_TASK
if [ -n "$t" ]; then
  if [[ $t =~ ^[A-Za-z0-9._-]+$ ]]; then
    if [ -n "$OTEL_RESOURCE_ATTRIBUTES" ]; then
      OTEL_RESOURCE_ATTRIBUTES="$OTEL_RESOURCE_ATTRIBUTES,faber.task=$t"
    else
      OTEL_RESOURCE_ATTRIBUTES="faber.task=$t"
    fi
    export OTEL_RESOURCE_ATTRIBUTES
  else
    echo "claude: FABER_INPUT_TASK is not a task id; faber.task left unset" >&2
  fi
fi
exec -a "$0" "@wrapped@" "$@"
'';

  # Git merge driver for the tracker (box git config: tracker-merge %O %A %B). The rule is the one portitor's gate recomputes
  # a landing merge with: git's own text merge when it is clean, else per record id: the side that changed it, the shared value, or refusal.
  trackerMerge = ''
#!@bash@
set -euo pipefail
PATH=@path@
base=$1 ours=$2 theirs=$3
out=$(mktemp "$ours.XXXXXX")
trap 'rm -f "$out"' EXIT
rc=0
@git@ merge-file -p --quiet "$ours" "$base" "$theirs" > "$out" || rc=$?
if [ "$rc" -gt 127 ]; then
  echo "tracker-merge: git merge-file failed ($rc)" >&2
  exit 2
fi
if [ "$rc" -gt 0 ]; then
  @jq@ -n -j --rawfile o "$base" --rawfile a "$ours" --rawfile b "$theirs" '
    def recs: [split("\n")[] | select(length > 0) | {raw: ., v: fromjson}];
    def byid: reduce .[] as $r ({};
      ($r.v.id) as $id
      | if ($id | type) != "string" then error("a record without a string id")
        elif has($id) then error("record \($id) appears twice")
        else .[$id] = $r end);
    ($o | recs) as $O | ($a | recs) as $A | ($b | recs) as $B
    | ($O | byid) as $oi | ($A | byid) as $ai | ($B | byid) as $bi
    | [$A[].v.id] + [$B[].v.id | select($ai[.] == null)] + [$O[].v.id | select($ai[.] == null and $bi[.] == null)]
    | [.[] as $id
       | ($oi[$id].v) as $ov | ($ai[$id].v) as $av | ($bi[$id].v) as $bv
       | if $av == $bv then $ai[$id]
         elif $av == $ov then $bi[$id]
         elif $bv == $ov then $ai[$id]
         else error("record \($id) changed differently on both sides") end
       | select(. != null) | .raw]
    | if length == 0 then "" else join("\n") + "\n" end' > "$out" 2> "$out.err" || {
    echo "tracker-merge: $(sed 's/^jq: error[^:]*: //' "$out.err")" >&2
    rm -f "$out.err"
    exit 1
  }
  rm -f "$out.err"
fi
cat "$out" > "$ours"
'';
in
{
  # --- claude-code: Anthropic native release binary (no npm) -------------------
  # The release is a Bun single-file executable: the Bun runtime with the app
  # appended after the ELF, located at runtime from an on-disk offset. ANY edit
  # that shifts the file layout breaks it, and there are two independent traps
  # (both verified empirically against 2.1.207):
  #   * `strip` (nix's default fixup) rewrites sections -> the offset is stale
  #     -> claude silently degrades to the bare Bun runtime. Hence dontStrip.
  #   * `patchelf --set-rpath` shoves the ELF version tables past EOF -> the
  #     loader segfaults before main(). So NO rpath may be added. autoPatchelfHook
  #     is safe ONLY because glibc is claude's sole NEEDED library: it sets the
  #     interpreter and adds no rpath. Keep buildInputs empty — a NEEDED lib
  #     beyond glibc would reintroduce the segfault.
  # Patching only the interpreter lets the kernel load the binary directly, so
  # /proc/self/exe stays claude (multi-call dispatch + CLAUDE_CODE_EXECPATH work).
  # Recipe cross-checked against github.com/sadjow/claude-code-nix.
  claude-code = final.stdenv.mkDerivation {
    pname = "claude-code";
    version = claudeVersion;
    src = final.fetchurl {
      url = "https://downloads.claude.ai/claude-code-releases/${claudeVersion}/${platform}/claude";
      sha256 = claudeSha256.${platform};
    };
    dontUnpack = true;
    dontStrip = true;                               # stripping corrupts the Bun trailer
    nativeBuildInputs = [ final.autoPatchelfHook final.makeBinaryWrapper ];
    installPhase = ''
      runHook preInstall
      install -Dm755 "$src" "$out/bin/.claude-unwrapped"
      # --inherit-argv0 preserves claude's argv[0]-based multi-call dispatch;
      # USE_BUILTIN_RIPGREP=0 + real rg on PATH avoids the embedded fast tool.
      makeBinaryWrapper "$out/bin/.claude-unwrapped" "$out/bin/.claude-wrapped" \
        --inherit-argv0 \
        --set DISABLE_AUTOUPDATER 1 \
        --set DISABLE_INSTALLATION_CHECKS 1 \
        --set USE_BUILTIN_RIPGREP 0 \
        --prefix PATH : ${final.lib.makeBinPath [ final.ripgrep final.procps final.bubblewrap final.socat ]}
      # A shell layer: makeBinaryWrapper sets fixed values only, and faber.task comes from the step's input at run time.
      substitute ${final.writeText "claude-task-attr" claudeTaskAttr} "$out/bin/claude" \
        --subst-var-by bash ${final.bash}/bin/bash \
        --subst-var-by wrapped "$out/bin/.claude-wrapped"
      chmod 755 "$out/bin/claude"
      runHook postInstall
    '';
    meta.description = "Claude Code native CLI (pinned Anthropic release, Bun single-file executable)";
  };

  # The tracker's merge driver, from the trackerMerge script above.
  tracker-merge = final.runCommand "tracker-merge" { } ''
    mkdir -p "$out/bin"
    substitute ${final.writeText "tracker-merge" trackerMerge} "$out/bin/tracker-merge" \
      --subst-var-by bash ${final.bash}/bin/bash \
      --subst-var-by git ${final.git}/bin/git \
      --subst-var-by jq ${final.jq}/bin/jq \
      --subst-var-by path ${final.lib.makeBinPath [ final.coreutils final.gnused ]}
    chmod 755 "$out/bin/tracker-merge"
  '';

  # --- spex: prebuilt signed release from the spexmachina repo ------------------
  # v0.1.0 is spexmachina's first tagged release, so the box installs the published
  # binary instead of building the repo at a rev. The asset is a STATICALLY linked
  # Go ELF (no interpreter, no NEEDED libs), so unlike br it needs no
  # autoPatchelfHook and no buildInputs — unpack and install.
  # To ship a newer spex: bump spexVersion + BOTH hashes above from the release's
  # manifest.json, and mirror the same values into ~/.local/share/versions.json
  # (the manifest of record — nothing reads it automatically; see its spex note).
  spex = final.stdenv.mkDerivation {
    pname = "spex";
    version = spexVersion;
    src = final.fetchurl {
      url = "https://github.com/dmitriyb/spexmachina/releases/download/v${spexVersion}/spex_${spexVersion}_linux_${spexArch}.tar.gz";
      sha256 = spexSha256.${spexArch};
    };
    sourceRoot = ".";                               # tarball holds LICENSE/README.md/spex at the root
    installPhase = ''install -Dm755 spex "$out/bin/spex"'';
    meta.description = "Spex Machina structural spec CLI (pinned signed release)";
  };

  # --- br (beads_rust): prebuilt glibc release, ELF autopatched ----------------
  br = final.stdenv.mkDerivation {
    pname = "br";
    version = brVersion;
    src = final.fetchurl {
      url = "https://github.com/Dicklesworthstone/beads_rust/releases/download/v${brVersion}/br-${brVersion}-linux_${brArch}.tar.gz";
      sha256 = brSha256.${brArch};
    };
    sourceRoot = ".";                               # tarball extracts `br` at the root
    nativeBuildInputs = [ final.autoPatchelfHook ];
    # The prebuilt (Rust) binary needs libgcc_s.so.1 for stack unwinding;
    # give autoPatchelfHook the gcc runtime lib to resolve it. (An rpath here is
    # fine — br is an ordinary ELF, not the fragile claude-code Bun executable.)
    buildInputs = [ final.stdenv.cc.cc.lib ];
    installPhase = ''install -Dm755 br "$out/bin/br"'';
    meta.description = "beads_rust issue tracker CLI";
  };

  bv = final.stdenv.mkDerivation {
    pname = "bv";
    version = bvVersion;
    src = final.fetchurl {
      url = "https://github.com/Dicklesworthstone/beads_viewer/releases/download/v${bvVersion}/bv_${bvVersion}_linux_${bvArch}.tar.gz";
      sha256 = bvSha256.${bvArch};
    };
    sourceRoot = ".";
    installPhase = ''install -Dm755 bv "$out/bin/bv"'';
    meta.description = "beads_viewer: the tracker's dependency graph, for triage-graph";
  };

  # --- portitor-client: the box's ONLY GitHub channel ---------------------------
  # The box holds no GitHub credential; every PR action (fetch/comment/review/
  # merge) is `portitor pr …`, forwarded over SSH to the gate, whose forced
  # command dispatches it and calls GitHub with ITS token. Baked into the image
  # up front like spex/br — no post-hoc delivery, one `faber build` ships it all.
  #
  # ONE binary, `portitor`, deliberately no `pr` alias: GNU coreutils (also in
  # this toolset) ships a bin/pr (the paginator), and the image's link-farm is
  # first-wins over alphabetically-sorted packages — an alias named `pr` would be
  # silently shadowed. Hooks and skills call `portitor pr …` directly.
  #
  # Trust + identity reuse the exact channel git already has in the box:
  #   * $GIT_SSH_COMMAND — set by the box's host-key phase — carries the pinned
  #     known-hosts file + StrictHostKeyChecking=yes, so the client trusts only
  #     the pinned gate (plain `ssh` would fail closed on an unknown host);
  #   * the forwarded ssh-agent supplies the one role key (role = fingerprint).
  # $PORTITOR_HOST names the gate container and comes from the template env —
  # explicit, no baked default. --repo is injected from $FABER_INPUT_REPO (the
  # step's bound repo input) when the caller didn't pass one.
  portitor-client = final.symlinkJoin {
    name = "portitor-client";
    paths = [
      (final.writeShellScriptBin "portitor" ''
        set -euo pipefail
        [ -n "''${PORTITOR_HOST:-}" ] || { echo "portitor: PORTITOR_HOST is not set — the template env must name the gate container" >&2; exit 1; }
        args=("$@")
        if [ "''${1:-}" = pr ] && [ -n "''${FABER_INPUT_REPO:-}" ] && [[ " $* " != *" --repo "* ]]; then
          args=("$@" --repo "$FABER_INPUT_REPO")
        fi
        # GIT_SSH_COMMAND is a command LINE (ssh + -o flags); word-split it on purpose.
        exec ''${GIT_SSH_COMMAND:-ssh} "git@$PORTITOR_HOST" portitor "''${args[@]}"
      '')
    ];
    meta.description = "in-box portitor client (SSH-forwarded, credential-less)";
  };

  # --- box-etc: minimal /etc identity database ---------------------------------
  # The nix image ships no /etc/passwd; after faber-box drops to the host uid,
  # ssh (invoked by git for the gate clone/push) hard-fails its getpwuid lookup
  # with "No user exists for uid N". Baking passwd/group into the image fixes it
  # with no bind mounts and no host paths: passwd is a lookup table, so one
  # machine-agnostic image lists every host uid the boxes run as — add a line
  # when a new host joins. Read-only image content, discarded with the container.
  box-etc = final.symlinkJoin {
    name = "box-etc";
    paths = [
      (final.writeTextDir "etc/passwd" ''
        root:x:0:0:root:/root:/bin/sh
        box:x:1000:1000:faber box (linux host):/home/box:/bin/sh
        boxm:x:502:20:faber box (mac host):/home/box:/bin/sh
      '')
      (final.writeTextDir "etc/group" ''
        root:x:0:
        box:x:1000:
        staff:x:20:
      '')
    ];
    meta.description = "minimal /etc passwd+group so in-box getpwuid resolves";
  };
}
