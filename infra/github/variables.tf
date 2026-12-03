variable "github_owner" {
  description = "Your GitHub username. The profile repository must have exactly this name for GitHub to show its README on your profile."
  type        = string

  validation {
    condition     = length(var.github_owner) > 0 && !startswith(var.github_owner, "YOUR_")
    error_message = "Set github_owner in terraform.tfvars to your real GitHub username."
  }
}
