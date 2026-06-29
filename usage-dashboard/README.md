# AI usage dashboard

Tracks usage/budget across three platforms and warns you before you run dry:

| Source | What's tracked | How |
|---|---|---|
| Claude Pro (`$20/mo`) | % of usage window consumed, reset time | Browser scrape (no public API exists) |
| Claude API (console) | Month-to-date spend | Anthropic Admin Usage/Cost API |
| DeepSeek API | Remaining prepaid balance | DeepSeek's `/user/balance` endpoint |
| opencode API keys | Month-to-date spend (estimate) | Local session-log aggregation |
| opencode Go subscription | % of usage window consumed, reset time | Browser scrape (no public API exists) |

One core (`core/aggregate.py`) polls all five, writes a cache, and evaluates
warn/critical thresholds. Two front ends read that same cache:

- **`/usage` skill** (Claude Code) — on-demand table, optionally `--refresh`
- **launchd job + `UserPromptSubmit` hook** — proactive alerts: a macOS
  notification fires on a schedule regardless of whether Claude Code is
  open; separately, if a threshold was crossed since you last typed a
  prompt in Claude Code, the hook surfaces a one-line warning in your next
  message. You may occasionally see both for the same breach — there's no
  public mechanism for an external process to push a message into an
  *already open* chat, so this hook-on-next-prompt approach is the
  practical substitute, not a true async channel.

## This is built but not yet wired to your accounts

Everything here was written and smoke-tested (collector error paths, the
aggregator's threshold/escalation/dedup logic, the hook's JSON contract, the
skill's table renderer) against synthetic data in a sandbox that has neither
macOS nor your credentials. Three things still need a real Mac and your
input:

1. **Run `./install.sh` on your Mac**, not in this sandbox. It installs
   Python deps + Playwright's Chromium, symlinks the skill into
   `~/.claude/skills/usage`, registers the hook in `~/.claude/settings.json`
   (merges safely, won't clobber existing hooks), and loads the launchd job.

2. **Set secrets** (e.g. in `~/.zshrc`): `DEEPSEEK_API_KEY`,
   `ANTHROPIC_ADMIN_API_KEY` (Console → Settings → **Admin** API keys — a
   regular `sk-ant-...` key won't have permission for the cost-report
   endpoint).

3. **Capture sessions for the two scraped sources** — both use SSO, so this
   is one manual interactive login each, then the session is cached:
   ```
   python3 auth/capture_session.py claude
   python3 auth/capture_session.py opencode
   ```
   Re-run either command whenever that collector reports an expired
   session.

4. **Verify the scrape targets in `config.yaml`.** I could not load
   claude.ai or opencode's account pages from this sandbox, so the usage
   URL and CSS selectors in `config.example.yaml` are best-effort, marked
   `NEEDS VERIFICATION`. After step 3, run:
   ```
   CLAUDE_WEB_DEBUG=1 python3 -c "from collectors import claude_web; print(claude_web.collect())"
   ```
   and check `data/claude_web_debug.png` / `.txt` to find the real
   selectors, then update `config.yaml`. Do the same for opencode's Go
   usage page (no debug dump wired up there yet — copy the pattern from
   `claude_web.py` if you need one, or just inspect the page's DOM directly
   in a real browser).

5. Likewise, `collectors/opencode.py`'s local-spend aggregation guesses at
   opencode's on-disk data directory and assumes message records have a
   `cost` field — opencode's storage format isn't a documented public
   contract, so confirm `OPENCODE_DATA_DIR` and the field names match your
   actual install (`ls -R ~/.local/share/opencode` or wherever it lives on
   your machine).

## Try it once everything above is done

```
python3 core/aggregate.py --notify   # what the launchd job runs every 30 min
```
Then in Claude Code: `/usage` (or `/usage --refresh` for a live pull instead
of the cache).

## Security notes

- No password is ever read or stored — `auth/capture_session.py` opens a
  real browser, you complete SSO by hand, and only the resulting session
  (cookies/local storage) is saved.
- Sessions and API keys are stored in the macOS Keychain
  (`auth/keychain.py`, via the `security` CLI), base64-encoded, never as
  plaintext files. `config.yaml`/`data/` hold no secrets — check `.gitignore`
  before committing this directory anywhere shared.
- Headless scraping only touches your own account's usage page; nothing
  here automates logins or bypasses 2FA.

## Known limitations

- Claude Pro and opencode Go numbers depend on scraping pages that can
  change layout at any time — if a collector starts erroring, it's most
  likely a selector that needs updating, not a bug in the aggregator.
- opencode API-key spend is a local estimate from session logs, not
  authoritative billing data.
- The Admin Usage/Cost API is relatively new on Anthropic's side; if
  `claude_api.py` starts getting unexpected response shapes, check
  https://docs.anthropic.com/en/api/admin-api/usage-cost/get-cost-report
