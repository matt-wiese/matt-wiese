# The GitHub provider talks to the GitHub API.
#
# Authentication: the provider reads a token from the GITHUB_TOKEN environment
# variable. Never put the token in a .tf or .tfvars file.
provider "github" {
  owner = var.github_owner
}
