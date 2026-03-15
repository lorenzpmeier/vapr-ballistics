from pydantic import BaseModel, Field, validator
from typing import List, Optional
from enum import Enum


class DragModelEnum(str, Enum):
    G1 = "G1"
    G7 = "G7"


class WeaponData(BaseModel):
    sight_height: float = Field(
        default=5.0,
        ge=0.5,
        le=25.0,
        description="Sight height in centimetres"
    )
    twist: Optional[float] = Field(
        default=None,
        ge=1.0,
        le=50.0,
        description="Barrel twist rate in inches per turn"
    )


class AmmoData(BaseModel):
    bc: float = Field(
        ge=0.1,
        le=2.0,
        description="Ballistic coefficient"
    )
    drag_model: DragModelEnum = Field(
        default=DragModelEnum.G1,
        description="Drag model type"
    )
    muzzle_velocity: float = Field(
        ge=150,
        le=1524,
        description="Muzzle velocity in m/s"
    )
    bullet_weight: Optional[float] = Field(
        default=None,
        ge=20,
        le=1000,
        description="Bullet weight in grains"
    )
    bullet_diameter: Optional[float] = Field(
        default=None,
        ge=0.1,
        le=1.0,
        description="Bullet diameter in inches"
    )


class AtmosphericData(BaseModel):
    temperature: float = Field(
        default=15.0,
        ge=-45.0,
        le=65.0,
        description="Temperature in Celsius"
    )
    pressure: float = Field(
        default=1013.25,
        ge=680.0,
        le=1085.0,
        description="Barometric pressure in hPa"
    )
    humidity: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Relative humidity (0-1)"
    )
    altitude: float = Field(
        default=0.0,
        ge=0.0,
        le=6100.0,
        description="Altitude in metres"
    )


class WindData(BaseModel):
    speed: float = Field(
        default=0.0,
        ge=0.0,
        le=160.0,
        description="Wind speed in km/h"
    )
    direction: float = Field(
        default=90.0,
        ge=0.0,
        le=360.0,
        description="Wind direction in degrees (0/360 = headwind, 90 = full-value right)"
    )


class CalculationRequest(BaseModel):
    weapon: WeaponData
    ammo: AmmoData
    atmosphere: AtmosphericData
    wind: WindData
    zero_distance: float = Field(
        default=200.0,
        ge=25.0,
        le=500.0,
        description="Zero distance in metres"
    )
    max_range: float = Field(
        default=1000.0,
        ge=100.0,
        le=3000.0,
        description="Maximum range in metres"
    )
    step_size: float = Field(
        default=100.0,
        ge=1.0,
        le=100.0,
        description="Step size in metres"
    )

    @validator('max_range')
    def validate_max_range(cls, v, values):
        if 'zero_distance' in values and v <= values['zero_distance']:
            raise ValueError('max_range must be greater than zero_distance')
        return v


class TrajectoryPoint(BaseModel):
    distance: float = Field(description="Distance in metres")
    drop: float = Field(description="Drop in centimetres")
    windage: float = Field(description="Windage in centimetres")
    velocity: float = Field(description="Velocity in m/s")
    energy: float = Field(description="Energy in Joules")
    time: float = Field(description="Time of flight in seconds")
    drop_adjustment: float = Field(description="Drop adjustment in Mil")
    windage_adjustment: float = Field(description="Windage adjustment in Mil")


class CalculationResponse(BaseModel):
    trajectory: List[TrajectoryPoint]
    zero_adjustment: float = Field(description="Zero adjustment in Mil")
    success: bool = True
    message: str = "Calculation completed successfully"


class ErrorResponse(BaseModel):
    detail: str
    error_code: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str
    timestamp: str
