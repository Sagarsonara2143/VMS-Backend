"""Master record conflicts."""


class MasterConflict(Exception):
    """A duplicate code, invalid reference or active dependency blocked a change."""
