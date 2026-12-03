# infra/github

Terraform that manages this profile repository's own GitHub settings. It's
built like ginkgo-leaf's `infra/github`, with one deliberate difference in the
ruleset (see below).

| File | Manages |
|---|---|
| `repository.tf` | The repository: features, merge options, security features. Adopted with an `import` block. |
| `rulesets.tf` | `protect-main`: no deletion, no force pushes, linear history. Pull requests aren't required, so the Refresh workflow can commit. |
| `actions.tf` | Which actions may run (GitHub's own plus `hashicorp/setup-terraform`), and a read-only default workflow token. |

Not managed here: the optional `PROFILE_TOKEN` secret (a secret in Terraform
would end up in the state file) and profile settings such as your bio and
pinned repositories, which the GitHub provider can't change.

## Token

Terraform needs a fine-grained personal access token with access to this
repository only:

| Permission | Access |
|---|---|
| Administration | Read and write |
| Contents | Read-only |
| Metadata | Read-only (added automatically) |

That's the same set as `terraform-ginkgo-leaf-github`, so you can also add this
repository to that token instead of making a new one.

## Running it

```sh
# In a terminal where GITHUB_TOKEN is set using 'read -rs GITHUB_TOKEN && export GITHUB_TOKEN'
terraform -chdir=infra/github init
terraform -chdir=infra/github plan
terraform -chdir=infra/github apply
unset GITHUB_TOKEN
```

The first plan should show `github_repository.profile` **will be imported**,
possibly with a few settings **updated in place**, and five resources to add:
the vulnerability alerts and Dependabot security updates settings, the
ruleset, and the two Actions permission settings. Stop if it shows `destroy`
or `must be replaced` for the repository: the import didn't match, so check
`github_owner` in `terraform.tfvars`.

Then `terraform -chdir=infra/github plan` again should say
`No changes. Infrastructure matches the configuration.`

## Changing a setting

Edit the `.tf` file, push (CI checks formatting and validates the config),
then run `plan` and `apply`. If you change a setting in the web UI instead, the
next `plan` shows it as drift and `apply` puts it back.

`.terraform.lock.hcl` is a copy of ginkgo-leaf's, so both repositories use the
same provider build (`integrations/github` 6.13.0) with the same checksums.

State is local (`terraform.tfstate`, git-ignored). `versions.tf` has a
commented-out `backend "s3"` block for moving it into the ginkgo-leaf state
bucket under its own key.

## Why pull requests aren't required here

See [ADR 0001](../../docs/adr/0001-let-the-refresh-workflow-push-to-main.md).
In short: the workflow that keeps the profile current commits to `main`, and a
rule requiring pull requests would block it.
