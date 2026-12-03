
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

##Sensör oluşturma
class SensorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    location: str = Field(min_length=1, max_length=150)
    sensor_type: str = Field(min_length=1, max_length=50)

    region: str | None = Field(default=None, min_length=1, max_length=150)
    installed_at: datetime | None = None

    @model_validator(mode="after")
    def set_region_from_location(self):
        if self.region is None:
            self.region = self.location
        return self


class SensorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    location: str
    sensor_type: str
    created_at: datetime
    region: str
    installed_at: datetime


class MeasurementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sensor_id: int
    value: float
    unit: str
    recorded_at: datetime


class MeasurementSummary(BaseModel):
    sensor_id: int
    measurement_count: int
    average_value: float | None
    minimum_value: float | None
    maximum_value: float | None


class HourlySummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sensor_id: int
    hour: datetime
    min_value: float
    max_value: float
    avg_value: float
    measurement_count: int
