# Engineering Handbook (Extract)

**Company:** Bluepeak Software Ltd
**Owner:** VP Engineering
**Last reviewed:** May 2026

## How we work

- Two-week sprints, starting on Wednesdays. Sprint planning ≤ 90 minutes.
- Every change ships behind a **feature flag** (LaunchDarkly) unless it is a
  pure refactor.
- Trunk-based development: short-lived branches, merged via pull request.

## Code review

- Every PR needs **at least one approval**; changes to payments or auth need
  two, one of whom must be a senior engineer.
- Reviews should be picked up within **one working day**. If you're blocked
  longer, post in **#eng-reviews**.
- Keep PRs under ~400 lines of diff where practical.

## CI/CD

- CI runs on GitHub Actions; a red main branch is a stop-the-line event.
- Deploys to production happen automatically on merge, Monday–Thursday.
  **No routine Friday deploys**; emergencies need on-call lead approval.
- Rollbacks are one click in the deploy dashboard — prefer roll-forward only
  for trivial fixes.

## On-call

- Engineers join the on-call rota after 3 months on a product team.
- Rotation is one week, primary + secondary, compensated at **£350/week**
  primary and £175/week secondary.
- Sev1 incidents page the primary; acknowledge within **15 minutes**.

## Incident severity

| Sev | Definition | Example |
|---|---|---|
| 1 | Product down or data at risk | Dashboards unavailable for all customers |
| 2 | Major feature degraded | Syncs delayed > 2 hours |
| 3 | Minor issue, workaround exists | One integration failing for one customer |

Post-incident reviews are blameless and due within 5 working days for Sev1/2.

## Tech stack (current)

Python 3.12 + FastAPI services, PostgreSQL, Redis, React/TypeScript frontend,
deployed on AWS (ECS Fargate) with Terraform. Data pipeline on dbt + Airflow.
