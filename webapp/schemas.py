from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class DriverDocument(Model):
    driver_id: str = Field(min_length=1, max_length=40, pattern=r"^\S+$")
    origin_id: str
    km: float | None = Field(default=0, strict=True)
    eta_s: StrictInt | None = 0
    load: StrictInt | None = 0
    online: bool = Field(default=True, strict=True)
    idle: bool = Field(default=True, strict=True)
    vehicle_type: str = "car"
    reachable: bool = Field(default=True, strict=True)
    reply_s: int = Field(default=10, ge=0, strict=True)
    accepts: bool = Field(default=True, strict=True)
    travel_s: int = Field(default=300, ge=0, strict=True)


class ScenarioDocument(Model):
    version: Literal[1] = 1
    id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=2000)
    pickup_id: str = "p1"
    destination_id: str = "p2"
    required_vehicle: str = "car"
    cancel_at_s: int | None = Field(default=None, ge=0, strict=True)
    search_limit_s: int = Field(default=60, gt=0, strict=True)
    offer_limit_s: int = Field(default=20, gt=0, strict=True)
    candidates: list[DriverDocument] = Field(default_factory=list, max_length=100)


class PolicyDocument(Model):
    rule: Literal["A", "B"] = "B"
    delta_s: int = Field(default=60, ge=0, strict=True)


class SimulationRequest(Model):
    scenario: ScenarioDocument
    policy: PolicyDocument


class CompareRequest(Model):
    scenario: ScenarioDocument | None = None
    suite: bool = Field(default=False, strict=True)


class PickupRequest(Model):
    lat: float = Field(ge=-90, le=90, strict=True)
    lon: float = Field(ge=-180, le=180, strict=True)
