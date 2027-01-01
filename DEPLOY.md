# Deployment guide (Cloudflare)

Ordinarium is deployed to Cloudflare Workers, Containers, D1, and Queues. The
former Lightsail deployment path was retired after the Phase 11 production
cutover and must not be recreated from this repository.

Production incident investigation, paging thresholds, access requirements, and
probe-handling principles are defined in
[`cloudflare/OPERATIONS_DIAGNOSTICS.md`](cloudflare/OPERATIONS_DIAGNOSTICS.md).
Read that policy before changing alert classification or Container behavior.

## Validation and staging

Pull requests run the Python, SQLite, Worker, and container checks in GitHub
Actions. The Python gate initializes one pristine seeded database per pytest
worker, copies it for each isolated test, runs deployment contracts once, and
runs the remaining behavioral suite in parallel. Markdown-only changes take a
documented fast path through the same required check. Pull-request workflows do
not receive deployment credentials and cannot change remote Cloudflare
resources.

The complete deterministic behavioral suite is a merge gate, not a production
deployment step. Staging rechecks the Worker and release-specific contracts,
then validates migrations, pinned images, container generations, health, and
public behavior. Production verifies the exact successful staging artifact and
repeats only production-specific migration, provenance, generation, health, and
public-readiness checks. Do not add the full application suite to staging or
production; improve the pull-request gate when broader coverage is needed.

The protected `main` branch requires the `Tests` check and requires pull-request
branches to be current before merge, including for administrators. CI therefore
runs the complete behavioral suite on the pull-request merge result and does not
repeat it on the resulting `main` push. The staging workflow remains triggered
by that push and performs the release-specific checks below.

Every commit merged to `main` runs `Deploy Cloudflare staging`. That workflow:

1. verifies the exact merged commit;
2. tests the Worker;
3. applies compatible staging D1 migrations;
4. deploys the staging alert Worker;
5. builds and pushes commit-tagged container images, resolves their immutable
   registry digests, and deploys the application with those exact digests;
6. checks queues, probes `/health` and login to wake and validate the web
   container, then checks per-application configuration, active/healthy instance
   state, the running web instance generation, CSRF, and Turnstile; and
7. retains an immutable staging release manifest for 90 days.

Cloudflare updates Worker code immediately and container instances through a
separate rollout. The release gate therefore does not use a stable
`wrangler containers list` image as proof of the new release because that summary
can remain stale after the detailed application and running instance metadata
have advanced. It compares each application's detailed configuration with the
exact digest built by the current workflow and requires the running public web
instance generation to equal the configured application generation before
capturing the manifest. See Cloudflare's [container rollout documentation](https://developers.cloudflare.com/containers/platform-details/rollouts/).

The `cloudflare-staging` GitHub environment owns its Cloudflare and Access
credentials. Do not copy those secrets into pull-request workflows.

## Production promotion

Leave the repository variable `ENABLE_CLOUDFLARE_PRODUCTION_DEPLOY` set to
`true` between releases. Set it to `false` to suspend new production deployments
during an incident. Review pending and running jobs separately. Merges to
`main` still deploy only to staging.

1. Find the successful `Deploy Cloudflare staging` run for the current tip of
   `main`. Record its run ID and exact 40-character SHA.
2. Verify the release in local Safari on staging. The maintainer can confirm
   the result directly. Automated health checks alone are insufficient.
3. Obtain explicit maintainer authorization for this release before dispatch.
4. Run `Promote Cloudflare production` from `main` with the staging run ID,
   commit SHA, and confirmation value `PROMOTE`.
5. The maintainer reviews and approves the protected `cloudflare-production`
   deployment in GitHub.
6. Wait for both jobs to succeed, then verify the login page and the affected
   production behavior. Use a hard refresh or private window for UI releases.
7. Record the staging run ID, production run URL, SHA, and verification result.

The workflow checks the current tip of `main` during verification and again
after approval before production changes. If the branch advances, verify the
new staging release and start a fresh promotion with its matching inputs.

The workflow rejects a failed or non-`main` staging run, a mismatched commit,
mutable container tags, missing secrets, or an empty production database. It
promotes the staging image digests rather than rebuilding them.

If a digest check fails, do not rerun an old production promotion: it reuses the
same manifest. Correct the staging rollout, create and verify a new successful
staging run, and promote that run instead. The detailed operator checklist is in
the [production promotion runbook](cloudflare/PHASE9_DEPLOYMENT_PATHS.md#production-promotion-runbook).

Production D1 contains live user writes. Do not roll traffic back to an old
SQLite database. Prefer a forward fix; any D1 Time Travel restore is a separate
destructive recovery decision.

## Configuration ownership

- `.github/workflows/deploy-cloudflare-staging.yml` owns automatic staging
  deployment.
- `.github/workflows/promote-cloudflare-production.yml` owns protected manual
  production promotion.
- `cloudflare/wrangler.jsonc` and
  `cloudflare/wrangler.alerts.jsonc` define the staging resources.
- `scripts/cloudflare/render_production_configs.py` renders production
  configuration from the tested release and protected environment values.
- `cloudflare/PHASE9_DEPLOYMENT_PATHS.md` documents the deployment controls and
  required GitHub environment configuration.
- `cloudflare/PHASE11_PRODUCTION_CUTOVER.md` records the migration and recovery
  boundaries.

Keep secrets out of the repository. Runtime application secrets and deployment
credentials belong only in their protected GitHub environments and Cloudflare
Worker secret stores.
