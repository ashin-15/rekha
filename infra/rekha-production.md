# Rekha production releases

GitHub Actions tests pull requests and each candidate from `main`. EC2 runs
the web, API, and worker. Neon `production` is the live database and Auth
branch. Neon `testing` is for development. CI starts its own disposable
PostgreSQL service and uses loopback Auth fixtures.

## Prepare EC2

1. Confirm the instance ID, service users, working directories, overrides,
   app checkout, and persistent upload path. Record the current healthy
   release and keep its archive and systemd overrides available. Verify an
   authorized recovery point for the Neon database and a recoverable copy of
   the persistent upload directory before applying migrations.
2. Configure a repository-scoped read-only GitHub deploy key at
   `/home/ubuntu/.ssh/rekha_production_ci` and verify GitHub's host key.
   Set the production checkout's `origin` to
   `git@github.com:ashin-15/rekha.git`. The installer preflights the remote
   using the same unprivileged identity as the application build.
3. Retain the database and workspace settings in the existing protected
   `/home/ubuntu/rekha/.env.local`. Verify that its pooled and direct PostgreSQL
   connections point to the same Neon production database. Test migrations
   on a disposable PostgreSQL copy before release.
4. Add the public HTTPS origin to the Neon production Auth trusted origins.
   Enable password signup and keep verification requirements and automatic
   verification messages off. Place the following values in a root-owned
   mode 0600 `/etc/rekha/production-web.env`. Generate a cookie secret with
   `openssl rand -base64 32`. Map the Neon ID of a dedicated authenticated
   smoke account to an issued **read-only** API credential. Keep the Auth
   smoke email and password in a separate root-owned mode 0600
   `/etc/rekha/production-smoke.env` under `REKHA_SMOKE_EMAIL` and
   `REKHA_SMOKE_PASSWORD`.

   ```dotenv
   AIGNITE_MODE=live
   AIGNITE_API_BASE_URL=http://127.0.0.1:8000
   AIGNITE_GOOGLE_LOGIN=0
   AIGNITE_GOOGLE_EMAIL_DOMAIN=
   AIGNITE_DEMO_CREDENTIAL_LOGIN=0
   REKHA_PUBLIC_ORIGIN=https://3.99.211.34
   NEON_AUTH_BASE_URL=<production Auth URL>
   NEON_AUTH_COOKIE_SECRET=<generated secret>
   AIGNITE_NEON_USER_CREDENTIALS='{"smoke-neon-user-id":"issued-read-only-api-credential"}'
   ```

5. Stop and disable the legacy polling timer if it was installed. Install the
   reviewed script from an operator-controlled file, then build a candidate on
   EC2 without switching traffic.

   ```sh
   sudo bash infra/rekha-ec2.sh --install
   sudo /usr/local/sbin/rekha-deploy --check "$TESTED_SHA"
   ```

The installer preserves the outgoing service overrides and applies its own
overrides only on cutover. Builds run as the app user and preserve the
persistent upload directory. Database migration connection details and
production credentials stay on the host.

## Configure AWS and GitHub

Use an authenticated AWS administrator session for this one-time setup.
Confirm that the instance is registered online in Systems Manager in the
production region. If necessary, attach or extend a dedicated instance
profile with `AmazonSSMManagedInstanceCore`. Retain existing instance
permissions. The agent must be at least version 3.3.2746.0 to deliver
the SSM parameter as an environment variable.

Generate the fixed command document from the reviewed source and create it
in the EC2 region.

```sh
bash infra/rekha-ec2.sh --ssm-document > /tmp/rekha-ssm-document.json
aws ssm create-document --region "$AWS_REGION" --name RekhaProductionDeploy \
  --document-type Command --document-format JSON \
  --content file:///tmp/rekha-ssm-document.json
```

Verify the document version in AWS and pin it in GitHub. A later script or
document update needs operator review. The command accepts a single
40-character lowercase commit SHA and invokes the root-owned deployer.
Use GitHub's OIDC provider in IAM with audience `sts.amazonaws.com`.
Configure the deployment role with an exact trust subject of
`repo:ashin-15@83629316/rekha@1462257115:ref:refs/heads/main`. This workflow
uses a branch-scoped identity. After a rename, read the repository's current
subject prefix from GitHub and update the exact IAM subject to match its
`main` branch. A GitHub environment would also change the OIDC subject and
needs a corresponding trust-policy update.

```sh
gh api repos/ashin-15/rekha/actions/oidc/customization/sub --jq .sub_claim_prefix
```

Restrict `ssm:SendCommand` to both the custom document ARN and the production instance
ARN. Grant `ssm:GetCommandInvocation` for result polling and no AWS
administration permissions. Do not grant access to generic shell documents.

Set these GitHub repository Actions variables.

| Variable | Value |
| --- | --- |
| `REKHA_DEPLOY_MODE` | `supervised` for the first release, `automatic` after acceptance |
| `REKHA_AWS_REGION` | EC2 region |
| `REKHA_INSTANCE_ID` | Production instance ID |
| `REKHA_AWS_ROLE` | GitHub OIDC deployment role ARN |
| `REKHA_SSM_DOCUMENT` | `RekhaProductionDeploy` |
| `REKHA_SSM_DOCUMENT_VERSION` | Reviewed numeric document version |
| `REKHA_PUBLIC_ORIGIN` | Canonical public HTTPS origin |

Require the CI checks on `main` and restrict who can change the workflows and
repository variables. Confirm private-repo plan support and Actions minutes
before selecting automatic mode. If enforced checks are unavailable, leave
automation off and use the operator's supervised release command after
confirming green CI for the exact SHA.

## Release and verify

Run **Rekha production** manually from GitHub `main` in supervised mode.
With AWS provisioning pending, an authorized operator can run the same
deployer on EC2 after confirming green CI for the current GitHub `main` SHA.

```sh
sudo /usr/local/sbin/rekha-deploy --deploy "$TESTED_SHA"
```

The deployer refuses stale revisions, builds out of place, serializes
production changes, applies pending migrations at cutover, and checks
systemd health, HTTPS routing, and signed-out and authenticated source
access. It records the deployed SHA in the command output. After the first
release, verify public HTTPS, signup without a verification step, sign-in,
reload, sign-out, a read-only source lookup, and denied access for an
unassigned account. Rehearse rollback to the preserved release, redeploy,
then verify a routine merge deploys automatically. Confirm a failed CI run
prevents deployment.

## Rollback and triage

If automated cutover checks fail, the deployer restores the outgoing release
and reports failure. For an incident after a successful release, an operator
can run `sudo /usr/local/sbin/rekha-deploy --rollback`. Check all three
processes, public HTTPS, and the restored app's expected sign-in flow. Keep
migrations compatible with the preserved application. A code rollback leaves
applied migrations in place. Use a separately reviewed Neon recovery plan
if a migration must be undone.

Use the GitHub run summary to locate the SSM command and identify the
requested revision. On EC2, inspect the SSM invocation output and run
`journalctl -u rekha-web -u rekha-api -u rekha-worker` for service failures.
Avoid copying credentials from environment files into diagnostics.

[GitHub AWS OIDC](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)
· [AWS Run Command](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command-setting-up.html)
· [Neon trusted domains](https://neon.com/docs/auth/guides/configure-domains)
