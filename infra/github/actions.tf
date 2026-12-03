# -----------------------------------------------------------------------------
# GitHub Actions permissions
#
# Only two actions run here: actions/checkout (GitHub's own) and
# hashicorp/setup-terraform (in CI). Everything else is blocked, including
# Marketplace "verified creators", until it's added to the list below.
# -----------------------------------------------------------------------------

resource "github_actions_repository_permissions" "profile" {
  repository      = github_repository.profile.name
  enabled         = true
  allowed_actions = "selected"

  allowed_actions_config {
    github_owned_allowed = true  # actions/checkout
    verified_allowed     = false # Nothing from the Marketplace is used.

    # Named one by one. Add a line here before using a new action in a workflow.
    patterns_allowed = [
      "hashicorp/setup-terraform@*",
    ]
  }
}

# The workflow token is read-only unless a workflow asks for more in its own
# `permissions:` block. Only refresh.yml does (contents: write, to commit the
# README and publish the cards). ginkgo-leaf relies on the same default for new
# repositories; here it's written down so a click in the web UI shows as drift.
resource "github_workflow_repository_permissions" "profile" {
  repository                       = github_repository.profile.name
  default_workflow_permissions     = "read"
  can_approve_pull_request_reviews = false
}
