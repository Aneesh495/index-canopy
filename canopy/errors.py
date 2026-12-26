class AuditError(Exception):
    """Stable, safe error codes for CLI, reports and acceptance checks."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)
