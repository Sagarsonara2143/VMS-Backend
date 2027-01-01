from django.db.models import TextChoices


class RegistrationMode(TextChoices):
    SELF = "self", "Self registration"
    ASSISTED = "assisted", "Security assisted"
    PRE_REGISTERED = "pre_registered", "Pre-registration"


class VisitState(TextChoices):
    INDUCTION = "induction_required", "Safety induction required"
    PENDING = "pending_approval", "Pending approval"
