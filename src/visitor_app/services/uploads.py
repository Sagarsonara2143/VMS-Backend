"""Private bounded uploads, never exposed by a media URL or an original filename."""

from uuid import uuid4

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from rest_framework.exceptions import ValidationError

from src.gate_app.services.security import registration_scope
from src.organization_app.services.masters import master_scope
from src.privacy_app.models import PrivacyNotice
from src.role_app.enums import Permission
from src.role_app.exception import RoleAccessDenied, RoleTargetUnavailable
from ..exception import RegistrationConflict
from ..models import RegistrationPolicy, RegistrationUpload, Visit
from .registration import _lock, audit, configured, current_policy, require_tables


def storage():
    return FileSystemStorage(location=settings.PRIVATE_UPLOAD_ROOT, base_url=None,
                             file_permissions_mode=0o600, directory_permissions_mode=0o700)


def upload(token, request_key, policy_id, category, file, consent, language, request_id):
    saved_key = None
    try:
        with registration_scope(token) as gate:
            require_tables()
            _lock(gate.tenant_id)
            policy = RegistrationPolicy.objects.filter(pk=policy_id, tenant_id=gate.tenant_id,
                                                        branch_id=gate.branch_id).first()
            if policy is None or current_policy(gate, policy.visitor_type_id) != policy:
                raise RegistrationConflict
            notice = configured(PrivacyNotice.objects.filter(pk=policy.notice_id, tenant_id=gate.tenant_id)).first()
            if notice is None or language not in notice.translations or (notice.consent_required and not consent):
                raise ValidationError({"consent": "Review the current privacy notice before uploading."})
            limit = policy.upload_limits.get(category)
            if not limit or (category != "other_document" and category not in policy.fields):
                raise ValidationError({"file": "This upload category is not enabled."})
            if file.size > limit or file.size == 0:
                raise ValidationError({"file": "The file exceeds the configured size limit or is empty."})
            data = file.read(limit + 1)
            mime = file.content_type
            valid = ((mime == "image/png" and data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB`\x82"))
                     or (mime == "image/jpeg" and data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9")))
            if category != "photograph" and mime == "application/pdf":
                valid = data.startswith(b"%PDF-") and b"%%EOF" in data[-1024:]
                valid = valid and not any(marker in data.lower() for marker in
                                          (b"/javascript", b"/embeddedfile", b"/openaction", b"/launch"))
            if not valid or len(data) > limit:
                raise ValidationError({"file": "Use an allowed image or PDF with matching file contents."})
            if Visit.objects.filter(tenant_id=gate.tenant_id, request_key=request_key).exists():
                raise RegistrationConflict
            previous = RegistrationUpload.objects.filter(tenant_id=gate.tenant_id, request_key=request_key,
                                                           category=category).first()
            if previous:
                raise RegistrationConflict
            file.seek(0)
            saved_key = storage().save(f"{gate.tenant_id}/{uuid4().hex}", file)
            row = RegistrationUpload.objects.create(
                tenant_id=gate.tenant_id, gate=gate, policy=policy, request_key=request_key,
                category=category, mime=mime, size=len(data), storage_key=saved_key, consent=consent, language=language,
            )
            audit(gate.tenant_id, None, row.pk, "private_upload", request_id)
            return {"id": str(row.pk), "category": category}
    except Exception:
        if saved_key:
            storage().delete(saved_key)
        raise


def download(actor, upload_id):
    with master_scope(actor) as grants:
        if Permission.ORGANIZATION not in grants:
            raise RoleAccessDenied
        require_tables()
        row = RegistrationUpload.objects.filter(pk=upload_id, tenant_id=actor.tenant_id).first()
        if row is None:
            raise RoleTargetUnavailable
        audit(actor.tenant_id, actor.user_id, row.pk, "private_download", actor.request_id)
        return storage().open(row.storage_key, "rb"), row.mime, str(row.pk)
