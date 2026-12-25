"""Field types that more than one schema uses. The limits match the database's own rules."""

from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

BloodGroup = Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Phone = Annotated[str, Field(max_length=20)]
StoragePath = Annotated[str, Field(min_length=1, max_length=500)]
Notes = Annotated[str, Field(max_length=2000)]


class InputModel(BaseModel):
    """Every request body inherits from this."""

    # Refuse fields we don't know, so a typo in the app shows up as an error.
    model_config = ConfigDict(extra="forbid")

    @field_validator("*")
    @classmethod
    def reject_null_characters(cls, value: Any) -> Any:
        # Postgres can't store them in text.
        if isinstance(value, str) and "\x00" in value:
            raise ValueError("Text can't contain null characters")
        return value


class HealthInput(InputModel):
    """Health details the app can send. Sending null clears a value."""

    age: Annotated[Decimal, Field(gt=0, le=120, decimal_places=1)] | None = None
    height_cm: Annotated[Decimal, Field(ge=30, le=260, decimal_places=1)] | None = None
    weight_kg: Annotated[Decimal, Field(ge=2, le=350, decimal_places=1)] | None = None
    blood_group: BloodGroup | None = None
    # May be left out, but can't be null.
    existing_diseases: Notes = ""


class HealthOutput(BaseModel):
    # Lets FastAPI build the response straight from a database row.
    model_config = ConfigDict(from_attributes=True)

    age: float | None
    height_cm: float | None
    weight_kg: float | None
    blood_group: str | None
    existing_diseases: str
