# -----------------------------------------------------------------------------
# Terraform and provider versions
#
# This folder is a "root module": the folder to run `terraform init/plan/apply`
# in. It manages the settings of this profile repository itself, the same way
# ginkgo-leaf's infra/github manages that repository.
# -----------------------------------------------------------------------------

terraform {
  # 1.10 or newer: import blocks with expressions (1.6+) and S3-native state
  # locking (1.10+), in case state moves to S3 later.
  required_version = ">= 1.10.0"

  required_providers {
    github = {
      # Same constraint as ginkgo-leaf, so both repositories run the same
      # provider. Dependabot opens a PR when a new version comes out.
      source  = "integrations/github"
      version = "~> 6.12"
    }
  }

  # State is stored locally, in terraform.tfstate next to this file
  # (git-ignored), like ginkgo-leaf's GitHub settings. To move it into the
  # existing state bucket later, uncomment this block and run
  # `terraform -chdir=infra/github init -migrate-state` with AWS credentials.
  #
  # backend "s3" {
  #   bucket       = "ginkgo-leaf-terraform-state"
  #   key          = "github/matt-wiese-profile/terraform.tfstate"
  #   region       = "us-west-2"
  #   use_lockfile = true
  # }
}
