# Public demonstration deployment

The public service is for synthetic exercises only. For a controlled trial use a separate, approved installation as described in [operations](operations.md). A privately hosted deployment needs identity, authorization, monitoring, retention, recovery and data governance review. Never connect the public service to utility systems.

## Deployment choice

Use one always-on Fly Machine with 1 GB RAM, one shared CPU and no volume. One process serves the compiled React UI and Python API on the same origin. The [Fly pricing example](https://fly.io/docs/about/pricing/) lists about USD 6.70 per 30 days for this size. Verify regional compute, network, logging, tax and account charges before provisioning. A single machine has downtime during replacement. Load testing, uptime targets and costs require a live trial.

[Render](https://render.com/pricing) and [Railway](https://railway.com/pricing) also support Docker and custom domains. Render offers managed web services with fixed instance tiers. Confirm memory headroom and idle behavior before using a smaller tier. Railway bills for usage under a plan minimum. Fly provides a direct machine size choice, TLS termination, health checks and an explicit one-machine configuration. A static site alone cannot serve the Python calculations.

## Rehearsal

Build from a clean reviewed checkout. The standard Dockerfile still starts the SDK CLI. The separate demo image uses the npm lockfile and Python constraints exported from the project lock. Refresh the constraints with the following command after a dependency change.

```bash
uv export --locked --extra operations --no-dev --no-emit-project --no-hashes --no-annotate --no-header > demo-constraints.txt
docker build -f Dockerfile.demo -t climagrid-demo .
docker run --rm -p 127.0.0.1:3100:8080 climagrid-demo
```

Use a trusted HTTPS reverse proxy for browser sessions. The public cookie requires a secure context. Plain HTTP on a remote host loses session continuity. Do not expose the service port directly. No NASA credentials, utility files or app secrets belong in this image. Keep deploy tokens outside the repository.

## Publication gates

1. Obtain approval for charges and public access. In the approved account reserve an available app name. Review fly.toml and set a spending alert. Run `fly deploy --app NAME --ha=false` from this checkout. Confirm exactly one machine and a healthy HTTPS endpoint at `/api/health`. No autoscaling, shared database or persistent volume is configured.
2. Test two clean browser profiles on the provider hostname. Confirm independent edits, reset, download and replay of the [evaluation kit](evaluation.md), imported GIS IDs and nulls, mobile layout and response to invalid files. Measure memory and latency under expected concurrency. Add upstream per-client controls before wide distribution.
3. With separate DNS approval, follow the provider's certificate and DNS instructions for app.climagrid.dev. Verify ownership, TLS and HTTP redirection. Configure the Lovable build's public VITE_DASHBOARD_URL to the verified HTTPS origin. Approve both PRs and website publication separately. Test all CTAs from the published page.
4. To roll back, remove the configured link and republish the previously approved website revision. Redeploy the previous reviewed image or stop the machine. Sessions are disposable. Check for ongoing charges.

## Public mode controls and limits

- The entry point uses a dedicated temporary directory. Secure, HttpOnly, host-only cookies select randomly keyed workspaces. The server stores token hashes. Sessions expire one hour after creation. Expired rows are swept each minute. Reset in the workspace switcher clears that browser session's imports and decisions. Browser tabs in one profile share a session.
- The demo accepts synthetic CSV and WGS84 point files. Each file is limited to 2 MiB. Each session supports 100 sites, 5,000 observation rows and 5,000 outlook rows. Live coordinate lookups and PDF rendering are disabled. Use printable HTML, CSV or GeoJSON.
- A process allows 100 sessions, 300 API requests including 45 writes per fixed minute, four concurrent API handlers and a Uvicorn concurrency ceiling of 24. Health probes bypass the application budget. Shared limits can be exhausted by one client. This is not a denial-of-service guarantee. Use edge timeouts, request-size enforcement and rate controls. Monitor 429/503 counts, disk and memory.
- No application access log is enabled. Review provider logs and crash policies for identifiers and IP addresses. Expiry is logical deletion. SQLite journals, files after an abrupt exit and host backups may retain bytes. Destroy disposable storage on retirement. Never log request bodies, notes or raw identifiers.

The project has no enterprise security certification or demonstrated field outcomes. The supplied pilot protocol and feedback form invite negative results. Email drafts require a reviewer to send the message from their own mail client.
