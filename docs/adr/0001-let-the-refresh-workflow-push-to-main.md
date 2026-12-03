# 1. Let the refresh workflow push to main

- **Status:** Accepted
- **Date:** 2026-12-03

## Context

GitHub shows a profile README only from the default branch of the
`matt-wiese/matt-wiese` repository. The Refresh workflow keeps that README
current: every six hours it regenerates the "Now building" section and, when
the text changed, commits it to `main` using the workflow's built-in token.

ginkgo-leaf protects `main` with a ruleset that requires a pull request and a
green `ci-passed` check, with no bypass actors. The same ruleset here would
reject every Refresh commit, because a direct push has no pull request and no
check results yet.

The usual way around that is a bypass actor. Rulesets accept GitHub Apps as
bypass actors, but GitHub doesn't reliably let the built-in Actions token
(the `github-actions[bot]` app) bypass rules, and allowing it would let any
workflow in the repository push past the protections. A dedicated GitHub App
with its own private key stored as a secret would work, but it adds a
credential to create, store and rotate for a repository whose worst failure is
a stale README.

## Decision

`protect-main` (infra/github/rulesets.tf) keeps only the rules a normal,
fast-forward push from the workflow can't break, and applies them to everyone,
with no bypass:

| Rule | Value |
|---|---|
| Restrict deletions | On |
| Block force pushes | On |
| Require linear history | On |
| Require a pull request | Off |
| Require status checks | Off |

CI still runs on every push to `main` and every pull request, so a bad change
shows up as a red run within minutes. Pull requests are still the normal path
for Dependabot and for any change worth a review.

## Consequences

- Human pushes to `main` aren't blocked, so a mistake can reach the profile
  before CI finishes. The impact is limited to how the profile looks.
- The workflow token only has `contents: write` in refresh.yml. The repository
  default stays read-only (infra/github/actions.tf), so no other workflow can
  push.
- To require pull requests later: create a GitHub App with Contents read and
  write, install it on this repository only, add it to `protect-main` as a
  bypass actor (`actor_type = "Integration"`, its App ID), mint its token in
  refresh.yml with `actions/create-github-app-token` (GitHub-owned, so already
  allowed), then add the `pull_request` and `required_status_checks` rules from
  ginkgo-leaf. Record that as a new ADR that supersedes this one.
