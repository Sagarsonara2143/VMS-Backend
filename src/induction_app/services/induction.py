"""Safety completion requires current content, elapsed video time, quiz and acknowledgement."""

import hashlib
import json

from django.db import IntegrityError
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from src.gate_app.services.security import _require_rls
from src.organization_app.models import Branch
from src.organization_app.services.masters import master_scope
from src.role_app.enums import Permission
from src.role_app.exception import RoleAccessDenied, RoleTargetUnavailable
from src.visitor_app.enums import VisitState
from src.visitor_app.exception import RegistrationConflict
from src.visitor_app.models import RegistrationEvent, VisitorType
from src.visitor_app.services.registration import audit, configured, learner_scope
from ..models import InductionAttempt, InductionContent, InductionProgress


def require_tables():
    _require_rls(InductionContent, InductionProgress, InductionAttempt, RegistrationEvent, VisitorType)


def current_content(visit):
    content = configured(InductionContent.objects.filter(
        tenant_id=visit.tenant_id, branch_id=visit.branch_id, visitor_type_id=visit.visitor_type_id,
    )).order_by("-version").first()
    return content if content and content.enabled else None


def create_content(actor, data):
    with master_scope(actor, write=True) as grants:
        if Permission.ORGANIZATION not in grants:
            raise RoleAccessDenied
        require_tables()
        for model, key in ((Branch, "branch_id"), (VisitorType, "visitor_type_id")):
            if not model.objects.filter(tenant_id=actor.tenant_id, pk=data[key], is_active=True).exists():
                raise RoleTargetUnavailable
        try:
            content = InductionContent.objects.create(tenant_id=actor.tenant_id, created_by=actor.user_id, **data)
        except IntegrityError as exc:
            raise RegistrationConflict from exc
        audit(actor.tenant_id, actor.user_id, content.pk, "induction_created", actor.request_id)
        return content


def _progress(visit, progress_id):
    require_tables()
    progress = InductionProgress.objects.filter(pk=progress_id, tenant_id=visit.tenant_id, visit=visit).first()
    if progress is None:
        raise RoleTargetUnavailable
    if current_content(visit) != progress.content:
        raise RegistrationConflict
    return progress


def start(receipt, language, actor=None):
    with learner_scope(receipt, actor) as visit:
        require_tables()
        content = current_content(visit)
        if content is None or language not in content.translations:
            raise RegistrationConflict
        progress, _ = InductionProgress.objects.get_or_create(
            tenant_id=visit.tenant_id, visit=visit, content=content, defaults={"language": language},
        )
        if progress.language != language:
            raise ValidationError({"language": "Continue in the language selected for this induction."})
        translated = content.translations[language]
        return {"id": str(progress.pk), "content_id": str(content.pk), "version": content.version,
                "video_url": translated["video_url"], "acknowledgement": translated["acknowledgement"],
                "questions": [{"prompt": q["prompt"], "options": q["options"]} for q in translated["questions"]],
                "duration_seconds": content.duration_seconds, "seconds": progress.seconds,
                "max_attempts": content.max_attempts, "attempts": progress.attempts,
                "pass_mark": content.pass_mark, "passed": progress.passed}


def update_progress(receipt, progress_id, seconds, actor=None):
    with learner_scope(receipt, actor) as visit:
        progress = _progress(visit, progress_id)
        elapsed = int((timezone.now() - progress.started_at).total_seconds())
        if seconds < progress.seconds or seconds > min(elapsed, progress.content.duration_seconds):
            raise ValidationError({"seconds": "Video progress cannot move backwards or exceed elapsed viewing time."})
        progress.seconds = seconds
        progress.save(update_fields=["seconds"])
        return {"seconds": progress.seconds, "complete": progress.seconds == progress.content.duration_seconds}


def submit_attempt(receipt, progress_id, request_key, answers, acknowledged, request_id, actor=None):
    with learner_scope(receipt, actor) as visit:
        progress = _progress(visit, progress_id)
        content = progress.content
        digest = hashlib.sha256(json.dumps([answers, acknowledged]).encode()).hexdigest()
        existing = InductionAttempt.objects.filter(tenant_id=visit.tenant_id, progress=progress,
                                                   request_key=request_key).first()
        if existing:
            if existing.request_digest != digest or existing.assisting_actor != (actor.user_id if actor else None):
                raise RegistrationConflict
            return {"passed": existing.passed, "score": existing.score, "attempts": existing.number}
        if progress.passed:
            return {"passed": True, "attempts": progress.attempts}
        if progress.seconds < content.duration_seconds:
            raise ValidationError({"video": "Complete the safety video before taking the quiz."})
        if progress.attempts >= content.max_attempts:
            raise ValidationError({"attempts": "The attempt limit has been reached. Contact site security."})
        questions = content.translations[progress.language]["questions"]
        if len(answers) != len(questions) or any(
            answer >= len(q["options"]) for answer, q in zip(answers, questions, strict=True)
        ):
            raise ValidationError({"answers": "Answer each question using an available option."})
        score = sum(answer == q["answer"] for answer, q in zip(answers, questions, strict=True)) * 100 // len(questions)
        progress.attempts += 1
        progress.passed = score >= content.pass_mark and acknowledged
        InductionAttempt.objects.create(tenant_id=visit.tenant_id, progress=progress, number=progress.attempts,
                                         score=score, acknowledged=acknowledged, passed=progress.passed,
                                         assisting_actor=actor.user_id if actor else None,
                                         request_key=request_key, request_digest=digest)
        progress.save(update_fields=["attempts", "passed"])
        if progress.passed:
            visit.state = VisitState.PENDING
            visit.save(update_fields=["state"])
        audit(visit.tenant_id, actor.user_id if actor else None, visit.pk, "induction_attempt", request_id)
        return {"passed": progress.passed, "score": score, "attempts": progress.attempts}


def require_current_completion(visit):
    """Call within the visit transition transaction; never trust the browser's completed screen."""
    require_tables()
    if not visit.policy.induction_required:
        return
    content = current_content(visit)
    if content is None or not InductionProgress.objects.filter(
        tenant_id=visit.tenant_id, visit=visit, content=content, passed=True,
    ).exists():
        raise RegistrationConflict
