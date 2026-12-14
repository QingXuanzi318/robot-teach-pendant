"""Unified backend exceptions."""
class BackendError(Exception): pass
class ValidationError(BackendError, ValueError): pass
class ManifestError(ValidationError): pass
class ConnectionError(BackendError): pass
class AxisLimitError(ValidationError): pass
class MotionError(BackendError): pass
