# VMS Backend

Django REST API for VMS, a multi-tenant visitor management platform. The React client is the sibling checkout [VMS-Frontend](../VMS-Frontend/README.md).

**Working now:** sign-in with MFA, password recovery, company registration and invitations, Stripe sandbox subscriptions, tenant roles, and organization settings with gates. Visitor, appointment and gate movement features are planned. Production currently exposes only the health endpoints.

## Where to look

| Need | Document |
|---|---|
| AI tool instructions | [AGENTS.md](AGENTS.md), and [CLAUDE.md](CLAUDE.md) for Claude Code |
| What to read for a task | [Task router](docs/TASK-ROUTER.md) |
| All documentation | [Documentation index](docs/README.md) |
| Engineering standard | [ai_coding_rules.md](ai_coding_rules.md) |
| Business scope and progress | [Phase 1 overview](project_docs/Phase1.md) and [implementation plan](project_docs/Phase1-Implementation-Plan.md) |
| What changed and when | [Update log](docs/doc-update-log.md) |

## Local setup

Requires Python 3.12 or later and PostgreSQL. Use synthetic accounts and local credentials only.

1. Create and activate a virtual environment.

   ```bash
   python -m venv venv
   venv\Scripts\activate           # Windows
   source venv/bin/activate        # Linux and macOS
   ```

2. Install the dependencies, once approved. `requirements-dev.txt` adds the test and lint tools to `requirements.txt`, which is all production needs. Versions are ranges and no lock file exists yet.

   ```bash
   python -m pip install --timeout 120 -r requirements-dev.txt
   ```

3. Copy `.env.example` to `.env` and fill in local values. Local settings read this file, and shell variables take precedence, including blank ones. Write one `KEY=value` per line. Quotes are optional, and comments go on their own line. Test and production settings never read this file.
4. Prepare the database. Follow [tenant setup](docs/tenant-setup.md) for migrations, the restricted runtime role and grants. For subscriptions, also follow [billing setup](docs/contracts/billing.md#database-rollout).
5. Choose an [email mode](docs/local-mail.md) and, if needed, configure the [Stripe sandbox](docs/contracts/stripe.md).
6. Check and run.

   ```bash
   python manage.py check
   python manage.py check_tenant_setup
   python manage.py runserver 127.0.0.1:8000
   ```

Confirm the connection with the [health acceptance steps](docs/contracts/health.md#local-acceptance).

## Settings

| Module | Use |
|---|---|
| `config.settings.local` | Default for `manage.py` |
| `config.settings.test` | Tests |
| `config.settings.production` | Default for ASGI and WSGI. Requires explicit hosts and HTTPS |

## Tests

```bash
python -m pytest -m "not postgres"   # no database needed
python -m pytest -m postgres         # needs isolated PostgreSQL
ruff check .
```

See the [testing guide](docs/testing/README.md) for required variables and database setup.

## Structure

```text
config/         settings, root URLs, health checks
common/         response envelope, errors, middleware, mail
src/            one Django app per domain
integrations/   external services
scripts/        database helpers and documentation check
docs/           technical documentation
project_docs/   business requirements and phase plan
```

## Making a change

Follow [AGENTS.md](AGENTS.md), whether or not you use an AI tool. Every change updates its tests, its documents and the [update log](docs/doc-update-log.md). Then run:

```bash
python scripts/check_docs.py
```
