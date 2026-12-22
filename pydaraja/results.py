"""Parsing for the results that Daraja posts to your result URL."""

from dataclasses import dataclass, field
from typing import Any

from .exceptions import DarajaError


@dataclass(frozen=True)
class DarajaResult:
    """Outcome of a request that Daraja processes in the background.

    A name that Daraja sends more than once in parameters has a list of its values.
    """

    result_code: str
    result_description: str | None = None
    conversation_id: str | None = None
    originator_conversation_id: str | None = None
    transaction_id: str | None = None
    parameters: dict[str, Any] = field(default_factory=dict)
    reference_data: dict[str, Any] = field(default_factory=dict)

    @property
    def succeeded(self) -> bool:
        """Whether Daraja processed the request successfully."""
        return self.result_code == "0"


def _key_values(container: Any, name: str) -> dict[str, Any]:
    """Flatten Daraja's Key/Value items, which can be a list or a single item."""
    items = container.get(name) if isinstance(container, dict) else None
    if isinstance(items, dict):
        items = [items]
    grouped: dict[str, list] = {}
    for item in items or []:
        # Daraja leaves out Value when it is empty
        grouped.setdefault(item["Key"], []).append(item.get("Value"))
    return {
        key: values[0] if len(values) == 1 else values
        for key, values in grouped.items()
    }


def parse_result(payload: dict) -> DarajaResult:
    """Parse the JSON body that Daraja posts to your result URL.

    :raises DarajaError: If the payload is not a Daraja result
    """
    try:
        result = payload["Result"]
        return DarajaResult(
            # sent as a number by some APIs and as text by others
            result_code=str(result["ResultCode"]),
            result_description=result.get("ResultDesc"),
            conversation_id=result.get("ConversationID"),
            originator_conversation_id=result.get("OriginatorConversationID"),
            transaction_id=result.get("TransactionID"),
            parameters=_key_values(result.get("ResultParameters"), "ResultParameter"),
            reference_data=_key_values(result.get("ReferenceData"), "ReferenceItem"),
        )
    except (KeyError, TypeError, AttributeError) as error:
        raise DarajaError("Not a valid Daraja result.") from error
