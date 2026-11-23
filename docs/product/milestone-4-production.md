# Milestone 4 production release

Milestone 4 went live on 2026-11-23 as release `m4-8c438e8a`. EC2 runs the
web app, API, and indexing worker. Neon holds the database, and OpenAPI
remains at `0.1.0`. [Production workspace](https://3.99.211.34/)

The deployment used a source archive based on `0b90aab` with the qualified
R8 backend, R9 backend, and product changes applied. The archive SHA-256 is
`8c438e8aa46255a12c50b589a18fa05cc36f0127256c73957f56bd78bb6fc155`. On the
host it is stored at `/home/ubuntu/rekha-m4-8c438e8a.tar.gz`. The source was
built on EC2 and deployed directly. The original Git checkout still holds
the prior application revision, `847b420`, and the deployment timer is
inactive.

## Running configuration

- The three systemd units run from subdirectories of
  `/home/ubuntu/rekha-releases/m4-8c438e8a`. Each has a
  `90-milestone-4.conf` override for its working directory and start command.
- The API override sets `AIGNITE_EXPERIMENT_SEARCH_FOCUS=1`. The verification
  run used lexical retrieval. This flag affects search ranking only.
- The release uses the existing environment and persistent upload storage.
  The direct Neon connection was used to apply migrations 007 through 010.
  The application and worker use the existing runtime connection.
  [R8 qualification](r8-ranking-evaluation.md)

## Verification and rollback

Public HTTPS returned HTTP 200 with a valid certificate, and HTTP redirected
to HTTPS with status 308. All three services were active. Authenticated search
and open findings returned successfully for Engineering and Support.
Engineering reopened a production citation whose quote and version matched
the active stored passage. Support received masked 404 responses for a known
restricted citation and an unknown ID. The seeded Auth conflict and freshness
journeys were verified on the disposable synthetic workspace.
[Milestone 4 acceptance](development-roadmap.md#milestone-4---qualify-model-assistance)

The first production cutover timed out waiting eight seconds for the Support
findings check. The rollback restored the prior application, and the additive
migrations stayed applied. A staged run on private loopback ports passed
against Neon. The second cutover passed with the revised verification timeout.
The two successful production findings requests took 7.83 and 7.99 seconds.
These are deployment smoke timings.

On the EC2 host, check the live release and public endpoint with:

```sh
systemctl show rekha-web rekha-api rekha-worker \
  -p Id -p ActiveState -p WorkingDirectory
systemctl is-active rekha-deploy.timer
curl -fsS --max-time 12 -o /dev/null -w 'HTTPS %{http_code}\n' https://3.99.211.34/
```

An application rollback uses the retained checkout. Stop the three units,
remove only their `90-milestone-4.conf` drop-ins, reload systemd, and start
the units again. Verify the working directories, authenticated application
routes, and public HTTPS afterward. Database migrations remain applied
after an application rollback.
