# -----------------------------------------------------------------------------
# The repository itself
# -----------------------------------------------------------------------------

# The repository is created with `gh repo create` and the code pushed first
# (docs/how-it-works.md). This block adopts it on the first `apply`; after
# that it does nothing, so it's fine to leave in place.
import {
  to = github_repository.profile
  id = var.github_owner
}

resource "github_repository" "profile" {
  # GitHub shows a repository's README on your profile only when the
  # repository has exactly your username as its name.
  name        = var.github_owner
  description = "Profile README. Refreshes itself from live GitHub data every six hours."
  visibility  = "public" # A profile README only shows from a public repository.
  topics      = ["github-profile", "profile-readme", "github-actions", "terraform", "python"]

  # --- Features ---------------------------------------------------------------
  has_issues      = false # Nothing to track here; ginkgo-leaf has the issues.
  has_projects    = false
  has_wiki        = false
  has_discussions = false

  # --- How pull requests merge ------------------------------------------------
  # Same as ginkgo-leaf: squash only, so a PR (yours or Dependabot's) becomes
  # one commit on main titled after the PR.
  allow_squash_merge          = true
  allow_merge_commit          = false
  allow_rebase_merge          = false
  squash_merge_commit_title   = "PR_TITLE"
  squash_merge_commit_message = "PR_BODY"

  allow_auto_merge       = true # "Merge when checks pass", handy for Dependabot PRs.
  allow_update_branch    = true
  delete_branch_on_merge = true

  # Secret scanning and push protection: free for public repositories. If you
  # ever save a token as a secret by mistake in a file, the push is blocked.
  security_and_analysis {
    secret_scanning {
      status = "enabled"
    }
    secret_scanning_push_protection {
      status = "enabled"
    }
  }

  # --- Safety -----------------------------------------------------------------
  # If this resource is ever removed from the config, archive the repository
  # instead of deleting it, and refuse to plan a destroy at all.
  archive_on_destroy = true

  lifecycle {
    prevent_destroy = true
  }
}

resource "github_repository_vulnerability_alerts" "profile" {
  repository = github_repository.profile.name
  enabled    = true
}

# When an alert fires, Dependabot opens a pull request with the fix.
resource "github_repository_dependabot_security_updates" "profile" {
  repository = github_repository.profile.name
  enabled    = true

  # GitHub only accepts security updates once alerts are on.
  depends_on = [github_repository_vulnerability_alerts.profile]
}
