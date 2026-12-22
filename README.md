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

> **Status:** December 2026. Foundations are done: the coming-soon page is live at ginkgo-leaf.com, deployed through staging with an approval gate for production. Work on the storefront has started. Nothing is for sale yet.

**Roadmap** · 1 of 5 milestones done

- [x] **December: foundations.** GitHub, AWS accounts, Terraform state, DNS, a "coming soon" page
- [ ] **January: the app.** Storefront and API skeleton; staging infrastructure
- [ ] **February: orders end to end.** Checkout, webhooks, order emails in staging; production stood up
- [ ] **March: reliability.** SLOs, alerting, canaries, runbooks, restore drills, game days
- [ ] **April: launch.**

<table>
<tr>
<td valign="top" width="50%">

**Latest decisions**

- [ADR 0015: Container registry: ECR in each environment's account](https://github.com/matt-wiese/ginkgo-leaf/blob/main/docs/adr/0015-container-registry.md)<br><sub>Accepted · Dec 17, 2026</sub>
- [ADR 0014: The API's container image](https://github.com/matt-wiese/ginkgo-leaf/blob/main/docs/adr/0014-api-container-image.md)<br><sub>Accepted · Dec 17, 2026</sub>
- [ADR 0013: API on Fastify, TypeScript compiled for production](https://github.com/matt-wiese/ginkgo-leaf/blob/main/docs/adr/0013-api-on-fastify.md)<br><sub>Accepted · Dec 15, 2026</sub>

</td>
<td valign="top" width="50%">

**Recently merged**

- [#93 fix: scan images using the registry-level setting](https://github.com/matt-wiese/ginkgo-leaf/pull/93)<br><sub>merged Dec 22, 2026</sub>
- [#92 fix: push single-manifest API images so ECR can scan them](https://github.com/matt-wiese/ginkgo-leaf/pull/92)<br><sub>merged Dec 22, 2026</sub>
- [#91 fix: make the API image scannable and harden it; refresh the API base image and strip setuid binaries](https://github.com/matt-wiese/ginkgo-leaf/pull/91)<br><sub>merged Dec 22, 2026</sub>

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
