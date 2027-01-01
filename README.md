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

> **Status:** January 2027. The coming-soon page is live at ginkgo-leaf.com. Behind a login, staging runs the storefront (with placeholder artwork), the API and its database, and deploys the first two on every change. Nothing is for sale yet.

**Roadmap** · 2 of 5 milestones done

- [x] **December: foundations.** GitHub, AWS accounts, Terraform state, DNS, a "coming soon" page
- [x] **January: the app.** Storefront and API skeleton; staging infrastructure
- [ ] **February: orders end to end.** Checkout, webhooks, order emails in staging; production stood up
- [ ] **March: reliability.** SLOs, alerting, canaries, runbooks, restore drills, game days
- [ ] **April: launch.**

<table>
<tr>
<td valign="top" width="50%">

**Latest decisions**

- [ADR 0020: PostgreSQL on RDS](https://github.com/matt-wiese/ginkgo-leaf/blob/main/docs/adr/0020-postgresql-on-rds.md)<br><sub>Accepted · Dec 31, 2026</sub>
- [ADR 0019: Deploying the API from GitHub Actions](https://github.com/matt-wiese/ginkgo-leaf/blob/main/docs/adr/0019-api-deploy-pipeline.md)<br><sub>Accepted · Dec 31, 2026</sub>
- [ADR 0018: Reaching the API through CloudFront](https://github.com/matt-wiese/ginkgo-leaf/blob/main/docs/adr/0018-api-through-cloudfront.md)<br><sub>Accepted · Dec 27, 2026</sub>

</td>
<td valign="top" width="50%">

**Recently merged**

- [#114 docs: mark January's work as done](https://github.com/matt-wiese/ginkgo-leaf/pull/114)<br><sub>merged Dec 31, 2026</sub>
- [#113 infra: add the staging database](https://github.com/matt-wiese/ginkgo-leaf/pull/113)<br><sub>merged Dec 31, 2026</sub>
- [#112 ci: deploy the API to staging on every change](https://github.com/matt-wiese/ginkgo-leaf/pull/112)<br><sub>merged Dec 31, 2026</sub>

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
