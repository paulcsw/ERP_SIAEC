# Deployment Runbook

This runbook prepares the reorganized ERP app for deployment.

Deployment verification must cover Aircraft Control, Workshop Floor and System Control routes.

## Build

Recommended container build:

```bash
docker compose -f docker-compose.dev.yml build app
```

For production, build from the repository root using the provided `Dockerfile` and pass environment through a deployment-managed secret store.

## Required Environment

- `DATABASE_URL`
- `SECRET_KEY`
- `AUTH_MODE`
- `AZURE_CLIENT_ID`
- `AZURE_CLIENT_SECRET`
- `AZURE_TENANT_ID`
- `AZURE_REDIRECT_URI`
- `TEAMS_WEBHOOK_URL`
- `GRAPH_MAIL_SENDER`
- `GRAPH_DEFAULT_RECIPIENTS`
- `DEBUG`
- `AUTO_MIGRATE_ON_STARTUP`

Use `AUTO_MIGRATE_ON_STARTUP=true` only for controlled non-production environments or when the deployment process intentionally applies additive migrations during startup. Production should normally run migrations as an explicit release step.

## Database Migration Procedure

1. Capture a verified backup before migration.
2. Record current Alembic revision.
3. Run `alembic -c alembic/alembic.ini upgrade head`.
4. Verify application health at `/health`.
5. Verify migration head from System Control -> Audit / Maintenance.
6. Run route, RBAC, shop access, period lock and UI/SSR smoke checks.

## Existing DB Additive Upgrade

The reorganization migrations are additive. They preserve compatibility anchors such as task items and task snapshots. Existing databases should be upgraded by applying migrations in order to head; do not drop or rewrite production tables as part of the reorganization.

## Rollback Approach

1. Stop application traffic.
2. Restore the pre-migration database backup when data rollback is required.
3. Redeploy the previous application image.
4. Confirm `/health`.
5. Review audit logs for writes attempted during rollback window.

## Healthcheck

Use `/health` for application and database connectivity. A successful response is:

```json
{"status":"ok"}
```

## Seed and Import Smoke

Run the smoke dataset/import flow in a non-production environment before production rollout. Imports must show row-level errors and should not mutate locked periods without approved correction policy.

## Auth Notes

`AUTH_MODE` supports the configured local, hybrid or Azure-backed modes. Local and hybrid modes are deployment choices; user roles and shop access remain enforced by the application.
