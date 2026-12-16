# Contributing

## Development setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
```

macOS / Linux uses the equivalent `source .venv/bin/activate`.

## Adding a preset

1. Copy `src/mifeng_runner/presets/qingchun-huliang.toml` to a new file.
2. Update `meta`, task names, `action_text`, points and steps for the new activity.
3. Set `activity.preset` in `config.toml` to the new preset name or file path.
4. Test with `--dry-run` first, then one task at a time on your own account.
5. Add your App version, iOS version, locale and any limitations to `docs/`.

## Layout

- `src/mifeng_runner/wda.py` — device discovery and WDA CLI wrapper
- `src/mifeng_runner/status.py` — accessibility tree parsing
- `src/mifeng_runner/workflow.py` — step engine and return-to-activity helper
- `src/mifeng_runner/planner.py` — point-goal arithmetic
- `src/mifeng_runner/config.py` — config defaults/template
- `src/mifeng_runner/cli.py` — commands
- `tests/` — offline tests; no phone required

## Privacy and test fixtures

- Never commit a real `config.toml`, UDID, session header, cookie, screenshot, capture, CA key or personal content.
- Use synthetic labels in tests, not a real account state.
- For UI changes, include a sanitized element label or screenshot crop. Remove usernames, avatars, school and account identifiers.

## Pull requests

- Keep changes scoped.
- Update README/docs when a command, config key or preset format changes.
- Run the offline tests and `python -m mifeng_runner --help` before submitting.
- Device-tested presets should note App version and iOS version in the PR description.
