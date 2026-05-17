"""VeoCrew domain error hierarchy.

A single root (:class:`VeoCrewError`) lets callers catch everything the system
raises deliberately, while subclasses let them discriminate config problems
from provider-auth problems from provider-request problems.
"""

from __future__ import annotations


class VeoCrewError(Exception):
    """Base class for every error VeoCrew raises deliberately."""


class ConfigError(VeoCrewError):
    """Configuration is missing or invalid."""


class ProviderAuthError(VeoCrewError):
    """A backing provider (VideoDB, Gemini) rejected our credentials."""


class ProviderRequestError(VeoCrewError):
    """A backing provider rejected the request or returned an unusable response."""
