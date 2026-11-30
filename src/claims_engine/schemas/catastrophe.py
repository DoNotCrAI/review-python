from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..models.catastrophe import Peril


class CatastropheIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32, pattern=r"^[A-Z0-9-]+$")
    name: str = Field(min_length=3, max_length=200)
    peril: Peril
    start_date: date
    end_date: date
    min_lat: float = Field(ge=-90, le=90)
    max_lat: float = Field(ge=-90, le=90)
    min_lon: float = Field(ge=-180, le=180)
    max_lon: float = Field(ge=-180, le=180)
    deductible_pct: Decimal = Field(gt=0, le=100)
    fast_track_limit: Decimal = Field(default=Decimal("5000"), ge=0)

    @model_validator(mode="after")
    def ranges(self) -> "CatastropheIn":
        if self.end_date < self.start_date:
            raise ValueError("end_date before start_date")
        if self.max_lat < self.min_lat or self.max_lon < self.min_lon:
            raise ValueError("empty bounding box")
        return self


class CatastropheOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    peril: Peril
    start_date: date
    end_date: date
    deductible_pct: Decimal
    fast_track_limit: Decimal
    active: bool


class TaggingResult(BaseModel):
    tagged: int
    fast_tracked: int
