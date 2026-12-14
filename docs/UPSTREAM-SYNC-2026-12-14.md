# Upstream sync policy and release triage (2026-12-14)

fork-drift: pinned at f97608f178 (v2026.9.24); security-only picks triaged from upstream releases.

Owner: **realmwatch lane** (Sen's fork-owner ruling, 2026-12-14 14:13). Upstream: `NousResearch/hermes-agent`.

## Policy

- **No full sync.** The fork stays pinned. Upstream rewrote most of the codebase in v0.22.0 (source −34 %,
  `gateway/run.py` 34,847 → 5,512 lines), so merging upstream is a migration, not a sync. That is a separate, deliberate
  project.
- **Security fixes only, cherry-picked or backported onto the pin**, triaged from upstream **releases and published
  advisories** (GitHub Security Advisories for the `hermes-agent` pip package), never from the commit stream.
- **Triage every new stable release** (not canaries). For each one, record a verdict per security item:
  - **applies**: the deployment uses the feature;
  - **n/a**: it doesn't, with the instrument that showed it;
  - **not affected**: the advisory's range excludes the pin.
  Append the next triage as a new dated file; don't edit this one.
- A fix that applies gets a backport branch from the pin, its own PR in this fork, and one cross-model review, the
  same as any security change. After the v0.22.0 rewrite, expect a backport, not a clean cherry-pick.

## What runs, and the pin

| | |
|---|---|
| Deployed on | familiar, `hermes-familiar-gateway` (user unit, Slack bot "Familiar") |
| Running code | `~/.local/share/hermes-familiar/src` (cwd of `python -m hermes_cli.main`; origin is this fork) and `~/.hermes/hermes-agent` (the venv's checkout, origin upstream), **both at `f97608f178`** |
| Pin | **`f97608f178` = upstream tag `v2026.9.24` = v0.21.5**, clean tree in both checkouts (read 2026-12-14) |
| This fork's `main` | **not** the pin: upstream as of 2026-08-08 (`7c2bc87f81`) + the docs note (#1) + the brotlicffi KEV fix (#2). The deployed venv already has brotlicffi 1.2.1.0, so #2's fix is live |
| Pin ref in the fork | branch **`familiar-pin`** at `f97608f178`. Backports land here, and the deployment should track it (open item 1) |

## Deployment surface (what a fix must touch to matter)

Read 2026-12-14 from `~/.hermes/profiles/familiar/config.yaml`, booleans and key names only:
- **Enabled:** `platforms.slack` (with `require_mention`), `gateway.standalone`, 2 plugins.
- **Absent:** dashboard, email, webhook/SMS/WhatsApp, A2A, Bot Desktop; `kanban.dispatch_in_gateway: false`.
- **Plugins:** only `jp_queue` and `sender_id`, symlinked from `~/Projects/hermes/plugin/`; no third-party plugin.
- **Listening sockets:** the gateway has **none** (`ss -ltnp` by its pid). Control: the same `ss` showed 34 listeners
  with owners on the host, so it can see them.
- **`approvals.mode: off`.** Upstream's approval-gate fixes therefore change nothing here (see open item 2).

## Advisories (all 14 published for `hermes-agent`, global DB + repo)

Ranges tested against 0.21.5 with `packaging` (`scratch/hermes-fork/advisories-vs-pin.py` in realmwatch). Control: at
0.22.0 the same script flags GHSA-p22p, so it can see a match.

| Advisory | Severity | Range | Pin 0.21.5 | Verdict |
|---|---|---|---|---|
| GHSA-rfch-f32v-386j (plugin enable-gate bypass: a `--no-enable` plugin runs by claiming an enabled plugin's name) | medium | ≤ 0.23.3, fixed 0.23.4 | **affected** | **Mitigated, not fixed.** It needs a malicious plugin on disk, and only our two in-house plugins are installed. Rule until a backport lands: **no third-party plugin installs** on this deployment. The 0.23.4 notes roll up ~229 PRs without naming the fix, so a backport means finding the commit first (open item 3) |
| GHSA-p22p-9ph6-gmrh / CVE-2026-130164 (Bot Desktop screen env) | high | ≥ 0.21.6, < 0.23.2 | not affected | Introduced after the pin; Bot Desktop is not used anyway |
| GHSA-8hwc-9vw4-p6q9 / CVE-2026-144411 (`/goal gate add` shell) | high | ≥ 0.20.1, < 0.21.1 | not affected | Fixed before the pin |
| 11 others (2026-05..07) | low–high | older ranges | not affected | Fixed before the pin |

## Stable releases after the pin: v0.21.6 … v1.0.4 (22 releases, 2026-10-08 … 12-14)

Security items, from each release's Security section, plus any CVE/GHSA/KEV line. 17 of the 22 have no security
section.

| Release | Item | Verdict |
|---|---|---|
| v0.21.6 | Dashboard auth hardening (Tenable TRA-725..728: XFF rate-limit bypass, audit-log size, `/auth/` body limit, non-loopback login-code redirect) | n/a: no dashboard, no listener |
| v0.21.6 | Automatic git calls could run an untrusted repo's own `clean`/`smudge`/`process` filter programs (#130661) | **applies in principle**: the gateway agent runs git in its workspaces. Exposure needs the agent to work in a repo someone else controls. **Backport candidate, low** (open item 4) |
| v0.21.6 | Email allowlist display-name spoofing (#125212) | n/a: no email platform |
| v0.22.0 | Secrets kept out of child processes and argv; sharper redaction; owner-only files at rest; wider SSRF guard; MCP OAuth callback; blank webhook secrets refused | Mostly n/a: no webhook, MCP OAuth or dashboard. Owner-only files: `~/.hermes/profiles/familiar` is already mode 0700 |
| v0.23.0 | More secret shapes masked; approval-gate coverage; URL host-parsing refusals; A2A browser/`Host` refusal; shell-hook consent | Approval gate: n/a (approvals off). A2A: n/a. Masking: nice to have, not a security boundary here |
| v0.23.2 | GHSA-p22p (above) | not affected |
| v1.0.0 | Unattended turns cannot ship code; approval gate and masking hardened | n/a while approvals are off and cron/kanban do not dispatch in the gateway |
| others | — | no security section |

**Result:** no cherry-pick needed today. One advisory affects the pin and is mitigated by configuration (GHSA-rfch). One
fix is a low-priority backport candidate (#130661).

## Accepted risk: no approval prompt, full permissions for JP (2026-12-14)

JP's words, relayed by Sen at 14:22 on 2026-12-14: **"Full, same as here."** Sen's ruling: keep it as is, record it
here as an accepted risk.

What is accepted:
- `approvals.mode: off`, so a request runs tools without a prompt.
- The model runs through `claude_bridge.py` as `claude -p --permission-mode bypassPermissions` for JP. The process is
  user `jp`, and jp has passwordless sudo, so a run started by JP can do anything JP can at a terminal, with nobody
  confirming each step.
- **Indirect prompt injection.** A run JP starts may read content nobody vetted: web pages, Slack messages it fetches,
  files, repositories. That content can steer privileged tool calls JP did not intend, by someone who is not
  allowlisted. Nothing in this deployment stops that, and it is accepted with the rest.

Entry gates (they limit who can START a run; they do not contain a run once started):
- `SLACK_ALLOWED_USERS` holds one user, JP. There is no allow-all and no `allow_bots`. `unauthorized_dm_behavior` is
  ignore and the pairing stores are empty.
- Slack has `require_mention`. The gateway has no listening socket, which removes one inbound surface. It does not
  stop outbound traffic, so it does not stop exfiltration.
- The one guest seen, Cassandra, is not allowlisted. The bridge's guest path is `dontAsk` and limited to WebSearch,
  WebFetch and `Bash(ask add:*)`. This restricts guests only, never JP's runs.

Containment of a started run: none beyond what JP has at a terminal. There is no sandbox, no egress filter and no
privilege drop.

Observability, which is not a bound (read 2026-12-14):
- Over the last 30 days there were 14 sessions and 53 turns, all JP's.
- hermes recorded 0 tool calls, on three instruments. Those instruments see hermes's own tools, not the tool calls
  made inside the bridge's `claude -p` subprocess. Bridge-side execution is **not currently observable**: 48 of the
  last 50 bridge session ids have no transcript under `~/.claude/projects` (tracked as Flow 7a2e0621, which persists
  them and adds a check).

What would reopen it (any of these goes back to Sen and JP before it ships):
- a change to who can start a run: the allowlist, pairing, `allow_bots`, authentication, or a second platform;
- a listener or a new inbound surface;
- a change to the bridge, the tools it enables, its permission mode, its runtime user or that user's sudo;
- access to materially new secrets or systems;
- a new workflow that reads untrusted content on a schedule or by default, such as repositories controlled by
  others (see open item 4) or a third-party plugin (see open item 3).

## Open items (owner realmwatch)

1. Point the deployment at the `familiar-pin` branch instead of a detached tag. Today `src` sits at a commit that
   `main` does not contain, so a future backport has nowhere to land. This is a deploy change, so it goes through the
   normal PR + review.
2. Closed 2026-12-14: `approvals.mode: off` is recorded as an
   [accepted risk](#accepted-risk-no-approval-prompt-full-permissions-for-jp-2026-12-14) (above). The item stays
   here, closed, so the numbering holds.
3. GHSA-rfch: find the fix commit in v0.23.3..v0.23.4 and judge whether it backports. Until then, no third-party
   plugins.
4. #130661 (git filter programs): backport if the gateway agent starts working in repos others control.

Next triage: at the next stable upstream release, or 2027-01-11, whichever is first.
