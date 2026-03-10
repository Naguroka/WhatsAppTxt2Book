from __future__ import annotations

import importlib
from typing import Dict, Type

from .base import BookingIntegration, IntegrationContext

_REGISTRY: Dict[str, Type[BookingIntegration]] = {}


class IntegrationNotFoundError(RuntimeError):
    pass


def register_integration(key: str, cls: Type[BookingIntegration]) -> None:
    if key in _REGISTRY:
        raise ValueError(f"Integration '{key}' already registered")
    _REGISTRY[key] = cls


def resolve_integration_class(identifier: str) -> Type[BookingIntegration]:
    if identifier in _REGISTRY:
        return _REGISTRY[identifier]

    module_name = identifier
    class_name = None
    if ":" in identifier:
        module_name, class_name = identifier.split(":", 1)
    elif "." in identifier:
        module_name, _, class_name = identifier.rpartition(".")

    if not class_name:
        raise IntegrationNotFoundError(
            f"Integration '{identifier}' is not registered and no class could be resolved."
        )

    module = importlib.import_module(module_name)
    cls = getattr(module, class_name)
    if not issubclass(cls, BookingIntegration):
        raise TypeError(f"Resolved class {cls} is not a BookingIntegration")

    _REGISTRY[identifier] = cls
    return cls


def create_integration(context: IntegrationContext, integration_identifier: str) -> BookingIntegration:
    cls = resolve_integration_class(integration_identifier)
    return cls(context)


__all__ = [
    "IntegrationNotFoundError",
    "register_integration",
    "resolve_integration_class",
    "create_integration",
]
