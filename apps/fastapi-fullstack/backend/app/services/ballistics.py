import logging
from typing import List
from ..models import (
    CalculationRequest,
    CalculationResponse,
    TrajectoryPoint,
    DragModelEnum
)

from py_ballisticcalc import (
    Calculator, DragModel, Ammo, Weapon, Atmo, Shot, Wind,
    TableG1, TableG7
)
from py_ballisticcalc.unit import (
    Distance, Velocity, Temperature, Weight, Pressure, Angular, Energy
)

logger = logging.getLogger(__name__)


class BallisticsService:
    """Service for performing ballistics calculations.

    All inputs are in SI / metric units as received from the API:
      - distances     : metres (except twist rate which stays inches/turn)
      - sight height  : centimetres
      - velocity      : m/s
      - temperature   : Celsius
      - pressure      : hPa
      - wind speed    : km/h  (converted to m/s before passing to library)
      - wind direction: degrees (0/360 head, 90 full-value right)

    All trajectory output values are returned in metric units.
    Adjustments remain in milliradians (Mil).
    """

    def __init__(self):
        self.calculator = Calculator()

    async def calculate_trajectory(
        self,
        request: CalculationRequest
    ) -> CalculationResponse:
        """Calculate trajectory based on input parameters."""
        try:
            logger.info(
                f"Starting trajectory calculation for range "
                f"{request.max_range} m"
            )

            # Build drag model
            drag_table = self._get_drag_table(request.ammo.drag_model)
            drag_model = DragModel(request.ammo.bc, drag_table)

            # Ammo — muzzle velocity in m/s, powder temp treated as ambient
            ammo = Ammo(
                drag_model,
                Velocity.MPS(request.ammo.muzzle_velocity),
                Temperature.Celsius(request.atmosphere.temperature)
            )
            if request.ammo.bullet_weight:
                ammo.bullet_weight = Weight.Grain(request.ammo.bullet_weight)

            # Weapon — sight height in cm, twist rate stays in inches/turn
            weapon = Weapon(
                sight_height=Distance.Centimeter(request.weapon.sight_height)
            )
            if request.weapon.twist:
                weapon.twist = Distance.Inch(request.weapon.twist)

            # Atmosphere — altitude in metres, pressure in hPa, temp in °C
            atmo = Atmo(
                altitude=Distance.Meter(request.atmosphere.altitude),
                temperature=Temperature.Celsius(request.atmosphere.temperature),
                pressure=Pressure.hPa(request.atmosphere.pressure),
                humidity=request.atmosphere.humidity
            )

            # Wind — speed converted km/h → m/s, direction in degrees
            shot = Shot(weapon=weapon, ammo=ammo, atmo=atmo)
            if request.wind.speed > 0:
                wind_mps = request.wind.speed / 3.6
                shot.winds = [Wind(
                    Velocity.MPS(wind_mps),
                    Angular.Degree(request.wind.direction)
                )]

            # Zero and calculate
            zero_distance = Distance.Meter(request.zero_distance)
            logger.info(f"Zero distance: {request.zero_distance} m")
            zero_adjustment = self.calculator.set_weapon_zero(
                shot, zero_distance
            )
            logger.info(f"Zero adjustment calculated: {zero_adjustment}")

            trajectory_range = Distance.Meter(request.max_range)
            trajectory_step = Distance.Meter(request.step_size)
            step_size = request.step_size
            logger.info(
                f"Range: {request.max_range} m, Step: {step_size} m"
            )

            result = self.calculator.fire(
                shot,
                trajectory_range=trajectory_range,
                trajectory_step=trajectory_step
            )

            all_trajectory_points = (
                result.trajectory
                if hasattr(result, 'trajectory')
                else [result]
            )

            # Keep only muzzle (0 m) and exact step-interval points
            trajectory_data = []
            for point in all_trajectory_points:
                distance_m = float(point.distance >> Distance.Meter)
                if distance_m == 0.0 or distance_m % step_size == 0.0:
                    trajectory_data.append(point)

            logger.info(
                f"Filtered to {len(trajectory_data)} points from "
                f"{len(all_trajectory_points)} total points"
            )

            trajectory_points = self._convert_trajectory_points(
                trajectory_data, request
            )

            logger.info(
                f"Trajectory calculation completed with "
                f"{len(trajectory_points)} points"
            )

            return CalculationResponse(
                trajectory=trajectory_points,
                zero_adjustment=float(zero_adjustment >> Angular.Mil),
                success=True,
                message="Calculation completed successfully"
            )

        except Exception as e:
            logger.error(f"Trajectory calculation failed: {str(e)}")
            raise ValueError(f"Calculation error: {str(e)}")

    def _get_drag_table(self, drag_model: DragModelEnum):
        if drag_model == DragModelEnum.G1:
            return TableG1
        elif drag_model == DragModelEnum.G7:
            return TableG7
        return TableG1

    def _convert_trajectory_points(
        self, result, request: CalculationRequest
    ) -> List[TrajectoryPoint]:
        """Convert py_ballisticcalc result to metric TrajectoryPoint list."""
        trajectory_points = []

        for point in result:
            # Energy in Joules
            energy = 0.0
            if hasattr(point, 'energy') and point.energy is not None:
                try:
                    energy = float(point.energy >> Energy.Joule)
                except Exception:
                    energy = 0.0

            # Manual KE if library returns zero and bullet weight is known
            # KE (J) = 0.5 * mass_kg * velocity_mps²
            if energy == 0.0 and request.ammo.bullet_weight:
                mass_kg = (request.ammo.bullet_weight / 7000.0) * 0.453592
                velocity_mps = float(point.velocity >> Velocity.MPS)
                energy = 0.5 * mass_kg * (velocity_mps ** 2)

            # Drop adjustment in Mil
            drop_adj = 0.0
            for attr in ('drop_angle', 'drop_adj', 'drop_adjustment'):
                if hasattr(point, attr):
                    drop_adj = float(getattr(point, attr) >> Angular.Mil)
                    break

            # Windage adjustment in Mil
            windage_adj = 0.0
            for attr in ('windage_angle', 'windage_adj', 'windage_adjustment'):
                if hasattr(point, attr):
                    windage_adj = float(getattr(point, attr) >> Angular.Mil)
                    break

            # Drop in centimetres
            drop_value = 0.0
            for attr, unit in (
                ('height', Distance.Centimeter),
                ('slant_height', Distance.Centimeter),
                ('y', Distance.Centimeter),
                ('drop', Distance.Centimeter),
            ):
                if hasattr(point, attr):
                    drop_value = float(getattr(point, attr) >> unit)
                    break

            # Windage in centimetres
            windage_value = 0.0
            for attr, unit in (
                ('windage', Distance.Centimeter),
                ('z', Distance.Centimeter),
            ):
                if hasattr(point, attr):
                    windage_value = float(getattr(point, attr) >> unit)
                    break

            trajectory_points.append(TrajectoryPoint(
                distance=float(point.distance >> Distance.Meter),
                drop=drop_value,
                windage=windage_value,
                velocity=float(point.velocity >> Velocity.MPS),
                energy=energy,
                time=float(point.time),
                drop_adjustment=drop_adj,
                windage_adjustment=windage_adj
            ))

        return trajectory_points

    def get_available_drag_models(self) -> List[str]:
        return [model.value for model in DragModelEnum]
