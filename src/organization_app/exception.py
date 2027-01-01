"""Master record conflicts."""


class MasterConflict(Exception):
    """A duplicate code, invalid reference or active dependency blocked a change."""


class MasterPlanRequired(MasterConflict):
    """Creation or reactivation requires valid paid capacity."""


class MasterLimitReached(MasterConflict):
    """The active record count has reached the purchased limit."""
