"""Run only as a separately approved maintenance operation on a selected company."""

from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from src.role_app.exception import RoleAccessDenied, RoleTargetUnavailable
from src.role_app.services.access import Actor
from src.tenant_app.exception import IsolationUnavailableError, TenantAccessDeniedError
from ...services.provisioning import enable_gate_administration


class Command(BaseCommand):
    help = "Add security.gate to one existing protected administrator template, with an audit event."

    def add_arguments(self, parser):
        parser.add_argument("--tenant-id", type=UUID, required=True)
        parser.add_argument("--actor-id", type=UUID, required=True)

    def handle(self, *args, **options):
        actor = Actor(options["actor_id"], options["tenant_id"], "gate-administrator-upgrade")
        try:
            changed = enable_gate_administration(actor)
        except (RoleAccessDenied, RoleTargetUnavailable, TenantAccessDeniedError, IsolationUnavailableError) as exc:
            raise CommandError(
                "Upgrade denied. Check active administrator membership, migrations and runtime privileges."
            ) from exc
        self.stdout.write("Gate administration enabled." if changed else "Gate administration is already enabled.")
