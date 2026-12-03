# How this profile works

The profile is a small production system of its own: a generator, a schedule,
tests in CI, and nothing that depends on a third-party service staying up.

```
profile.toml ──▶ scripts/refresh.py ──┬──▶ assets/header-{dark,light}.svg ─┐
                     ▲                ├──▶ README.md (between markers) ────┴─▶ main (only if changed)
GitHub GraphQL API ──┘                └──▶ stats-{dark,light}.svg ─────────▶ output branch (replaced each run)
```

| Part | Source | Updated |
|---|---|---|
| Header banner | `profile.toml` → `[banner]` | When `profile.toml` or the script changes |
| "Now building" section | `ginkgo-leaf`: README status line and roadmap, `docs/adr/`, merged pull requests | Every six hours, committed only when it changed |
| Activity card | Your last 12 months of contributions and your public repos' languages | Every six hours, published to the `output` branch |
| Intro, links, toolbox | Written by hand in `README.md` | Whenever you edit them |

Dark and light versions of each image are picked by GitHub's theme through
`<picture>` and `prefers-color-scheme`. The banner's leaves sway slowly and
stop for anyone with reduced motion turned on.

## Setting it up

1. Create the profile repository. Its name must match your username exactly:

   ```sh
   cd matt-wiese
   git init -b main && git add -A && git commit -m "Profile README"
   gh repo create matt-wiese --public --source . --push
   ```

2. Run the refresh once by hand so the `output` branch (the activity card)
   exists: `gh workflow run refresh.yml`, or Actions → Refresh → Run workflow.
   Until then the activity card shows as a broken image.

3. Optional: count private work. The workflow's own token sees public
   activity only. Create a fine-grained personal access token with read-only
   access to the repositories you want counted and save it as a repository
   secret named `PROFILE_TOKEN`. Languages are always measured on public
   repositories only, so private code is never described on the card.

If you later protect `main` with a ruleset that requires pull requests, add
GitHub Actions as a bypass actor, or the refresh can't commit README changes.

## Changing things

| To change | Edit |
|---|---|
| Name, tagline, chips on the banner | `[banner]` in `profile.toml` |
| Which project is featured, how many ADRs and PRs | `[featured]` in `profile.toml` |
| Languages left out of the activity card | `[stats]` in `profile.toml` |
| Colors | `THEMES` in `scripts/refresh.py` |
| Anything else in the README | `README.md`, outside the `BEGIN`/`END` markers |

Check a change before pushing:

```sh
python3 scripts/refresh.py --offline        # redraws the banner, no network
python3 -m unittest discover -s tests -v    # the same tests CI runs
GITHUB_TOKEN=$(gh auth token) python3 scripts/refresh.py   # full run with live data
```

A full local run rewrites `README.md` and puts the cards in `build/`
(git-ignored), so you can open them before anything is published.

## When something breaks

Each part fails on its own and keeps its last good version: if the API is
down, yesterday's card and README section stay up, and the run turns red so
GitHub emails you. The run's summary page says which part failed.

| Symptom | Likely cause |
|---|---|
| CI fails on "Banner matches profile.toml" | You edited `profile.toml` without redrawing. Run `python3 scripts/refresh.py --offline` and commit `assets/`. |
| Refresh fails with HTTP 401 | `PROFILE_TOKEN` expired. Renew it, or delete the secret to fall back to the workflow token. |
| "README.md needs exactly one `<!-- BEGIN:featured -->`" | A marker was edited or duplicated. Put back one `BEGIN` and one `END` line. |
| Activity card looks out of date | GitHub caches README images for a few minutes, sometimes longer. Check the `output` branch for the latest card. |
| Scheduled runs stopped | GitHub turns off schedules in public repositories after 60 days without activity. Re-enable the workflow from the Actions tab. |

Everything runs on the Python standard library (3.11 or newer), so there are
no packages to install or update; Dependabot only watches the workflow
actions.
