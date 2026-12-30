# Agent harness (container ground base)

Enforcement scaffolding baked into the Docker Claude images. Part of the larger plan (see the design doc); this directory is **Phase 0** — the lean, usable floor.

## Files

- **`managed-settings.base.json`** — Claude Code *managed* settings, installed **root-owned** at `/etc/claude-code/managed-settings.json` in `Dockerfile.base`. Managed settings are the **highest precedence** layer — the agent (running as `dev`) cannot override or edit them. Baseline = **honest-path anti-bypass** deny rules (block the obvious `--no-gpg-sign`, `--no-verify`, `core.hooksPath` overrides). Inherited by the personal image.

  Its `journal hook` entries keep the progress journal of each session (`headless/.local/bin/journal`) and only record; at the start of a session one shows the owner, once, which hooks have failed since the last session. Its `miss hook` entries record a mistake the owner marks with `miss:` in a message, a choice dialog or a refusal (`headless/.local/bin/miss`), and hold the turn open until the agent has recorded where and why it was made, three times at most. `good:` marks work done well the same way, and the agent records the method to repeat. The conversation around the place is kept with the record, which then needs no transcript. With a mistake the hook also names the groups whose correction is on, and after a compaction it returns the open review of that session (`headless/.local/bin/miss-review`).

  Its `mandate hook` entries (`headless/.local/bin/mandate`) do nothing in a session without a mandate, except refusing the agent the commands that switch one on, off or raise its limit, and, in the session that led a run to its end, what a run never does, until the owner writes there. With one, they refuse what a mandate never covers, writes to the files it fixes, launches past the limit or at twice a step's planned cost, and agents of a kind or model that no open step names (at the launch where its text shows them, otherwise at the agent's first call); they hold the turn open while nothing is running, and put the mandate back into the context after a compaction and into every subagent. They match command text, so they are a guard and not a wall: the acceptance compares the fixed files by hash and runs the check of every finished step again, and the owner's commands count only when the transcript shows them typed.

- **`managed-settings.work.json`** — **overlay** copied over the base file in `Dockerfile.work` (managed settings are a single file, so this is a **superset**, not a merge). The **dcw lockdown**: the agent may edit/read/build/test but **must not commit or push** — you do those yourself. Covers every commit-creating porcelain (`commit`/`merge`/`rebase`/`cherry-pick`/ `revert`/`am`) plus `push`. Backstopped by the touch key (anything that slips still needs a physical touch). Its hooks are those of the base file; what they record stays on the work volume. `docker/claude/tests/test_miss.py` fails when the two files differ in hooks.

## Important: these are NOT the wall

The deny rules are positional command-string globs — **defeatable** (git plumbing, libgit2, REST, shell obfuscation). They stop the *casual/accidental* bypass and give immediate value, but they are **not** a hard boundary. In the work container the real backstop for the commit/push lockdown is the **touch key**: anything that slips a deny rule still needs a physical YubiKey touch to produce a valid signature. Treat this managed-settings layer as honest-path fast feedback, **not** a guarantee.

## Precedence note

`/etc/claude-code/managed-settings.json` outranks user (`~/.claude/settings.json`) and project (`.claude/settings.json`) settings, and a managed `deny` holds even under `--dangerously-skip-permissions` / bypass mode. Because the file is root-owned and `dev` can't write it, the agent cannot disable these in-session.
