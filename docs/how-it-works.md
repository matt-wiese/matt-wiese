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
| Header banner | `profile.toml` → `[banner]`, and the leaf in `assets/ginkgo-leaf.png` | When either one or the script changes |
| "Now building" section | `ginkgo-leaf`: README status line and roadmap, `docs/adr/`, merged pull requests | Every six hours, committed only when it changed |
| Activity card | Your last 12 months of contributions and your public repos' languages | Every six hours, published to the `output` branch |
| Intro, links, toolbox | Written by hand in `README.md` | Whenever you edit them |
| Repository settings and `main` protection | Terraform in `infra/github/` | When you run `terraform apply` |

Dark and light versions of each image are picked by GitHub's theme through
`<picture>` and `prefers-color-scheme`. The banner's leaves sway slowly and
stop for anyone with reduced motion turned on. The leaf PNG is embedded in the
banner SVG as data, because an SVG shown as a README image can't load other
files.

## Setting it up

1. Create the profile repository and push. Its name must match your username
   exactly:

   ```sh
   cd matt-wiese
   git init -b main && git add -A && git commit -m "chore: profile README"
   gh repo create matt-wiese --public --source . --remote origin --push \
     --description "Profile README"
   ```

2. Bring the repository under Terraform. With a token loaded as in
   ginkgo-leaf's setup (Administration: read and write on this repository;
   adding it to the ginkgo-leaf token works too):

   ```sh
   terraform -chdir=infra/github init
   terraform -chdir=infra/github plan    # 1 to import, 5 to add, 0 to destroy
   terraform -chdir=infra/github apply
   terraform -chdir=infra/github plan    # No changes.
   unset GITHUB_TOKEN
   ```

   [infra/github/README.md](../infra/github/README.md) says what the plan
   should look like and what each file manages.

3. Run the refresh once by hand so the `output` branch (the activity card)
   exists: `gh workflow run refresh.yml`, or Actions → Refresh → Run workflow.
   Until then the activity card shows as a broken image.

4. Optional: `pre-commit install` for the same local checks as ginkgo-leaf.

5. Optional: count private work. The workflow's own token sees public
   activity only. Create a fine-grained personal access token with read-only
   access to the repositories you want counted and save it as a repository
   secret named `PROFILE_TOKEN`. Languages are always measured on public
   repositories only, so private code is never described on the card.

`main` is protected against deletion and force pushes, but pull requests
aren't required, because the Refresh workflow commits to it.
[ADR 0001](adr/0001-let-the-refresh-workflow-push-to-main.md) explains why and
how to tighten it later.

## Changing things

| To change | Edit |
|---|---|
| Name, tagline, chips on the banner | `[banner]` in `profile.toml` |
| The leaf picture | Replace `assets/ginkgo-leaf.png` (transparent PNG, about 600 px wide, stem's end at the bottom middle), then run `python3 scripts/refresh.py --offline` |
| Which project is featured, how many ADRs and PRs | `[featured]` in `profile.toml` |
| Languages left out of the activity card | `[stats]` in `profile.toml` |
| Colors | `THEMES` in `scripts/refresh.py` |
| Anything else in the README | `README.md`, outside the `BEGIN`/`END` markers |
| Repository settings, `main` protection, allowed actions | `infra/github/*.tf`, then `terraform apply` |

Check a change before pushing:

```sh
python3 scripts/refresh.py --offline        # redraws the banner, no network
python3 -m unittest discover -s tests -v    # the same tests CI runs
terraform fmt -recursive && terraform -chdir=infra/github validate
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
| Refresh push fails with `GH013: Repository rule violations` | A rule that blocks direct pushes was added to `protect-main`. See ADR 0001 before adding one. |
| A workflow fails with "not allowed to be used" | The action isn't on the allow list. Add it to `patterns_allowed` in `infra/github/actions.tf` and apply. |
| `terraform plan` wants to change a setting you didn't touch | Someone changed it in the web UI. `apply` puts it back; the code is the source of truth. |
| "README.md needs exactly one `<!-- BEGIN:featured -->`" | A marker was edited or duplicated. Put back one `BEGIN` and one `END` line. |
| Activity card looks out of date | GitHub caches README images for a few minutes, sometimes longer. Check the `output` branch for the latest card. |
| Scheduled runs stopped | GitHub turns off schedules in public repositories after 60 days without activity. Re-enable the workflow from the Actions tab. |

Everything runs on the Python standard library (3.11 or newer), so there are
no packages to install or update; Dependabot only watches the workflow
actions.
