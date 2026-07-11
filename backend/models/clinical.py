"""Clinical input models: the patient data that enters a triage run.

Every vital sign is optional and defaults to None, never to zero. A missing
value is clinically distinct from a value of zero, and silently treating a
missing SpO2 as 0 would fabricate a critical red flag. Downstream tools decide
how to handle absent parameters (NEWS2 cannot be fully scored without them).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class ConsciousnessLevel(StrEnum):
    """ACVPU scale. 'C' (new confusion) is the ACVPU addition to classic AVPU.

    In NEWS2, ALERT scores 0 and every other level scores 3.
    """

    ALERT = "A"
    CONFUSION = "C"  # new-onset confusion / delirium
    VOICE = "V"
    PAIN = "P"
    UNRESPONSIVE = "U"


class Sex(StrEnum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"
    UNKNOWN = "unknown"


class Vitals(BaseModel):
    """A single snapshot of vital signs. All fields optional-with-explicit-missing."""

    respiratory_rate: int | None = Field(
        default=None, ge=0, le=80, description="Breaths per minute"
    )
    spo2: int | None = Field(
        default=None, ge=0, le=100, description="Oxygen saturation, percent (NEWS2 Scale 1)"
    )
    on_oxygen: bool | None = Field(
        default=None, description="True if receiving any supplemental oxygen"
    )
    temperature: float | None = Field(default=None, ge=25.0, le=45.0, description="Degrees Celsius")
    systolic_bp: int | None = Field(
        default=None, ge=0, le=300, description="Systolic blood pressure, mmHg"
    )
    heart_rate: int | None = Field(
        default=None, ge=0, le=300, description="Heart rate, beats per minute"
    )
    consciousness: ConsciousnessLevel | None = Field(
        default=None, description="ACVPU level of consciousness"
    )

    model_config = {"extra": "forbid"}


class PatientHistory(BaseModel):
    """Structured background for the patient. All optional; age drives some rules."""

    age: int | None = Field(default=None, ge=0, le=130, description="Age in years")
    sex: Sex | None = Field(default=None)
    current_meds: list[str] = Field(
        default_factory=list, description="Current medications, generic names preferred"
    )
    comorbidities: list[str] = Field(
        default_factory=list, description="Key comorbidities / relevant history"
    )

    model_config = {"extra": "forbid"}
