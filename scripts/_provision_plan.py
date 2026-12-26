"""Decide whether a saved cluster plan can be applied automatically."""

import json


def allows_apply(document: str) -> bool:
    """Allow only understood, non-destructive actions in a saved plan.

    Examples
    --------
    >>> allows_apply('{"resource_changes": [{"change": {"actions": ["read"]}}]}')
    True
    >>> allows_apply('{"resource_changes": [{"change": {"actions": ["delete"]}}]}')
    False
    """

    try:
        data = json.loads(document)
    except json.JSONDecodeError:
        return False
    if not isinstance(data, dict) or not isinstance(data.get("resource_changes"), list):
        return False
    for resource in data["resource_changes"]:
        if not isinstance(resource, dict) or not isinstance(
            resource.get("change"), dict
        ):
            return False
        if resource["change"].get("actions") not in (
            ["no-op"],
            ["create"],
            ["read"],
            ["update"],
        ):
            return False
    return True
