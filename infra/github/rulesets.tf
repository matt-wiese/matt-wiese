# -----------------------------------------------------------------------------
# Branch ruleset: the rules that protect `main`
#
# Different from ginkgo-leaf on purpose: the Refresh workflow commits straight
# to main, so this ruleset only uses rules that a normal, fast-forward push
# from the workflow can't break. Requiring pull requests or status checks would
# block those pushes, and GitHub doesn't reliably let the built-in Actions
# token bypass a ruleset. The reasoning, and how to tighten this later, is in
# docs/adr/0001-let-the-refresh-workflow-push-to-main.md.
#
# As in ginkgo-leaf, there are no bypass actors: these rules apply to you too.
# -----------------------------------------------------------------------------

resource "github_repository_ruleset" "main" {
  name        = "protect-main"
  repository  = github_repository.profile.name
  target      = "branch"
  enforcement = "active"

  conditions {
    ref_name {
      # ~DEFAULT_BRANCH follows the default branch even if it's ever renamed.
      include = ["~DEFAULT_BRANCH"]
      exclude = []
    }
  }

  rules {
    # Nobody can delete main.
    deletion = true

    # No force pushes: history on main can't be rewritten. The workflow never
    # force-pushes main; it rebases and retries if main moved under it.
    non_fast_forward = true

    # No merge commits on main. Your `pull.ff only` setting and the workflow's
    # `git pull --rebase` both keep history linear already; this enforces it.
    required_linear_history = true
  }
}

# The `output` branch holds the generated stats cards. The workflow replaces
# it with a force push on every run, so it's deliberately not protected; if it
# were deleted, the next run (at most six hours later) recreates it.
