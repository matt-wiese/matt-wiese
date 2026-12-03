output "repository_url" {
  description = "Web address of the repository."
  value       = github_repository.profile.html_url
}

output "profile_url" {
  description = "Where the README shows up."
  value       = "https://github.com/${var.github_owner}"
}

output "ruleset_id" {
  description = "ID of the protect-main ruleset (Settings > Rules > Rulesets)."
  value       = github_repository_ruleset.main.ruleset_id
}
