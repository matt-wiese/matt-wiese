<!--
  Profile README for github.com/matt-wiese.
  Text between BEGIN and END markers is rewritten by .github/workflows/refresh.yml.
  Everything else is hand-written: edit it freely. See docs/how-it-works.md.
-->

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/header-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/header-light.svg">
  <img alt="Matt Wiese: building Ginkgo Leaf in public, a real shop on AWS, run like production." src="assets/header-light.svg" width="100%">
</picture>

I'm building [**Ginkgo Leaf**](https://ginkgo-leaf.com), a small shop for handmade wooden pet urns from Edmonds, Washington, and running it the way production systems should be run: every resource in Terraform, deploys through GitHub Actions with short-lived OIDC credentials, separate staging and production AWS accounts, and SLOs, alarms and runbooks in place before launch. Decisions get written down as ADRs, and all of it happens in public.

[ginkgo-leaf.com](https://ginkgo-leaf.com) · [LinkedIn](https://www.linkedin.com/in/matt-wiese)

<!-- BEGIN:featured -->

### Now building: [Ginkgo Leaf](https://github.com/matt-wiese/ginkgo-leaf) [![CI](https://github.com/matt-wiese/ginkgo-leaf/actions/workflows/ci.yml/badge.svg)](https://github.com/matt-wiese/ginkgo-leaf/actions/workflows/ci.yml)

> **Status:** GitHub setup now completed (December 2026). Nothing is for sale yet.

**Roadmap** · 0 of 5 milestones done

- [ ] **December: foundations.** GitHub, AWS accounts, Terraform state, DNS, a "coming soon" page
- [ ] **January: the app.** Storefront and API skeleton; staging infrastructure
- [ ] **February: orders end to end.** Checkout, webhooks, order emails in staging; production stood up
- [ ] **March: reliability.** SLOs, alerting, canaries, runbooks, restore drills, game days
- [ ] **April: launch.**

<table>
<tr>
<td valign="top" width="50%">

**Latest decisions**

- [ADR 0006: Separate AWS accounts for staging and production](https://github.com/matt-wiese/ginkgo-leaf/blob/main/docs/adr/0006-aws-account-structure.md)
- [ADR 0005: Manage Google Workspace by hand, not with Terraform](https://github.com/matt-wiese/ginkgo-leaf/blob/main/docs/adr/0005-manage-gws-by-hand.md)<br><sub>Accepted · Dec 5, 2026</sub>
- [ADR 0004: Rename the project to Ginkgo Leaf](https://github.com/matt-wiese/ginkgo-leaf/blob/main/docs/adr/0004-rename-to-ginkgo-leaf.md)<br><sub>Accepted · Nov 30, 2026</sub>

</td>
<td valign="top" width="50%">

**Recently merged**

- [#42 infra: add staging certificate validated through the DNS role](https://github.com/matt-wiese/ginkgo-leaf/pull/42)<br><sub>merged Dec 8, 2026</sub>
- [#43 ci: validate only root modules in CI](https://github.com/matt-wiese/ginkgo-leaf/pull/43)<br><sub>merged Dec 8, 2026</sub>
- [#41 infra: add static-site module with private bucket and CloudFront](https://github.com/matt-wiese/ginkgo-leaf/pull/41)<br><sub>merged Dec 8, 2026</sub>

</td>
</tr>
</table>

<!-- END:featured -->

### Activity

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/matt-wiese/matt-wiese/output/stats-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/matt-wiese/matt-wiese/output/stats-light.svg">
  <img alt="Matt's GitHub activity over the last 12 months: contributions, streaks, pull requests, reviews and top languages." src="https://raw.githubusercontent.com/matt-wiese/matt-wiese/output/stats-light.svg" width="100%">
</picture>

### Toolbox

| Area | What I'm using |
|---|---|
| **Infrastructure** | Terraform · AWS Organizations · ECS Fargate · RDS PostgreSQL · CloudFront + S3 · SES · Cognito |
| **Delivery** | GitHub Actions with OIDC · Terraform-managed repo settings and rulesets · Dependabot · pre-commit · gitleaks |
| **Application** | React · TypeScript · Vite · Node.js · Stripe Checkout and webhooks |
| **Reliability** | CloudWatch dashboards and alarms · Synthetics canaries · SLOs · runbooks · restore drills |

<sub>This profile refreshes itself every six hours from live GitHub data. [How it works](docs/how-it-works.md).</sub>
