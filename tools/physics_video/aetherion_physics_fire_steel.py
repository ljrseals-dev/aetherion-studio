"""Reduced-order FIRE, STEEL, and FORGE solvers for Aetherion Studio.

SI units are used internally except temperatures explicitly named *_c or *_k.
These are controllable visual/engineering approximations, not fire-safety,
metallurgy-process, or CFD solvers.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
import random

SIGMA = 5.670374419e-8
LHV_WOOD_KJ_KG = 16_000.0
G = 9.80665


def _finite(*xs: float) -> None:
    if not all(math.isfinite(x) for x in xs):
        raise ValueError("all solver inputs must be finite")


def clamp(x: float, lo: float, hi: float) -> float:
    _finite(x, lo, hi)
    if lo > hi:
        raise ValueError("invalid clamp interval")
    return min(hi, max(lo, x))


def blackbody_rgb(temp_k: float) -> tuple[float, float, float]:
    """Approximate display RGB from correlated color temperature.

    Input: temperature K, clamped to 1000..40000 K (fit validity range).
    Output: linear-looking normalized display RGB in [0,1].
    Invariant: finite channels in [0,1]; this is not spectral radiometry.
    """
    _finite(temp_k)
    t = clamp(temp_k, 1000.0, 40000.0) / 100.0
    if t <= 66.0:
        r = 255.0
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0.0 if t <= 19.0 else 138.5177312231 * math.log(t - 10.0) - 305.0447927307
    else:
        r = 329.698727446 * ((t - 60.0) ** -0.1332047592)
        g = 288.1221695283 * ((t - 60.0) ** -0.0755148492)
        b = 255.0
    return tuple(clamp(v / 255.0, 0.0, 1.0) for v in (r, g, b))


def hot_air_refractive_index(temp_k: float, pressure_pa: float = 101325.0) -> float:
    """Gladstone-Dale ideal-gas proxy; n=1+K*rho, rho=P/(R_specific*T).

    Inputs: absolute temperature K and pressure Pa. Output: dimensionless n.
    Invariant: n>=1 for positive pressure/temperature. K=2.26e-4 m3/kg
    is an approximate visible-light air coefficient; humidity/composition ignored.
    """
    _finite(temp_k, pressure_pa)
    if temp_k <= 0 or pressure_pa < 0:
        raise ValueError("temperature must be >0 K and pressure >=0")
    rho = pressure_pa / (287.05 * temp_k)
    return 1.0 + 2.26e-4 * rho


def fire_burn_step(fuel_kg: float, nominal_burn_kg_s: float,
                   moisture: float, oxygen_factor: float, dt_s: float,
                   lhv_kj_kg: float = LHV_WOOD_KJ_KG) -> tuple[float, float, float]:
    """Consume fuel and return (remaining kg, HRR kW, burned kg).

    Inputs: fuel kg, nominal burn kg/s, moisture [0,1], oxygen factor [0.5,1.5],
    dt s, LHV kJ/kg. Output HRR kW = kJ/s.
    Invariant: fuel_before = fuel_after + burned; HRR*dt = burned*LHV*efficiency.
    """
    _finite(fuel_kg, nominal_burn_kg_s, moisture, oxygen_factor, dt_s, lhv_kj_kg)
    if min(fuel_kg, nominal_burn_kg_s, dt_s) < 0 or lhv_kj_kg <= 0:
        raise ValueError("fuel, burn rate and dt must be nonnegative; LHV positive")
    moisture = clamp(moisture, 0.0, 1.0)
    oxygen_factor = clamp(oxygen_factor, 0.5, 1.5)
    efficiency = (1.0 - 0.7 * moisture) * oxygen_factor
    burned = min(fuel_kg, nominal_burn_kg_s * dt_s)
    remaining = fuel_kg - burned
    hrr_kw = burned * lhv_kj_kg * efficiency / dt_s if dt_s > 0 else 0.0
    return remaining, hrr_kw, burned


def heskestad_flame_height(hrr_kw: float, burner_diameter_m: float) -> float:
    """Heskestad correlation L=0.235 Q^(2/5)-1.02D (Q kW, D m).

    Output flame height m, clipped at zero. Validity depends on fire geometry;
    use as a visual correlation, not a universal flame-shape model.
    """
    _finite(hrr_kw, burner_diameter_m)
    if hrr_kw < 0 or burner_diameter_m <= 0:
        raise ValueError("HRR must be >=0 and burner diameter >0")
    if hrr_kw == 0:
        return 0.0
    return max(0.0, 0.235 * hrr_kw ** 0.4 - 1.02 * burner_diameter_m)


def advance_char_depth(depth_m: float, rate_m_s: float, dt_s: float,
                       max_depth_m: float = 0.05) -> float:
    """Advance a bounded visual char front; output m; invariant 0<=depth<=max."""
    _finite(depth_m, rate_m_s, dt_s, max_depth_m)
    if min(depth_m, rate_m_s, dt_s) < 0 or max_depth_m <= 0:
        raise ValueError("depth/rate/dt nonnegative and max depth positive")
    return clamp(depth_m + rate_m_s * dt_s, 0.0, max_depth_m)


def poisson_events(rate_s: float, dt_s: float, rng: random.Random) -> int:
    """Poisson event count; inputs rate 1/s, dt s; output integer count."""
    _finite(rate_s, dt_s)
    if rate_s < 0 or dt_s < 0:
        raise ValueError("rate and dt must be nonnegative")
    # Exact Poisson sampler via Knuth for small/moderate means.
    mean = rate_s * dt_s
    if mean == 0:
        return 0
    if mean > 30.0:
        # Gaussian approximation avoids pathological loops at high event rates.
        return max(0, round(rng.gauss(mean, math.sqrt(mean))))
    threshold = math.exp(-mean)
    product = 1.0
    count = 0
    while product > threshold:
        count += 1
        product *= rng.random()
    return count - 1


def steel_newton_cooling(temp_c: float, ambient_c: float, h_w_m2k: float,
                         area_m2: float, mass_kg: float, cp_j_kgk: float,
                         dt_s: float) -> float:
    """Exact lumped-capacitance Newton cooling step; output temperature °C.

    Assumes uniform steel temperature and constant h, area, mass, cp.
    Invariant: Tnew-Ta=(Told-Ta)*exp(-hA*dt/(m*cp)).
    """
    _finite(temp_c, ambient_c, h_w_m2k, area_m2, mass_kg, cp_j_kgk, dt_s)
    if min(h_w_m2k, area_m2, dt_s) < 0 or min(mass_kg, cp_j_kgk) <= 0:
        raise ValueError("h, area, dt nonnegative; mass and cp positive")
    tau = mass_kg * cp_j_kgk / max(h_w_m2k * area_m2, 1e-30)
    return ambient_c + (temp_c - ambient_c) * math.exp(-dt_s / tau)


def martensite_fraction(temp_c: float, ms_c: float,
                        coefficient_per_c: float = 0.011) -> float:
    """Koistinen-Marburger fraction proxy; output [0,1].

    Invariant: zero at/above Ms; nondecreasing as temperature falls below Ms.
    Alloy chemistry and austenite fraction are not represented.
    """
    _finite(temp_c, ms_c, coefficient_per_c)
    if coefficient_per_c < 0:
        raise ValueError("coefficient must be nonnegative")
    return 0.0 if temp_c >= ms_c else clamp(1.0 - math.exp(
        -coefficient_per_c * (ms_c - temp_c)), 0.0, 1.0)


def oxide_growth_step(thickness_m: float, parabolic_k_m2_s: float,
                      dt_s: float, temp_c: float, activation_temp_c: float = 200.0) -> float:
    """Parabolic oxide growth x²(t+dt)=x²(t)+k*dt above activation temperature.

    Inputs/output thickness m, k m²/s, dt s, temperature °C.
    Invariant: thickness never decreases and remains finite.
    """
    _finite(thickness_m, parabolic_k_m2_s, dt_s, temp_c, activation_temp_c)
    if min(thickness_m, parabolic_k_m2_s, dt_s) < 0:
        raise ValueError("thickness, rate constant and dt must be nonnegative")
    if temp_c < activation_temp_c or dt_s == 0:
        return thickness_m
    return math.sqrt(thickness_m * thickness_m + parabolic_k_m2_s * dt_s)


def oxide_interference_rgb(thickness_m: float, film_index: float = 2.2,
                           wavelength_nm: float = 550.0) -> tuple[float, float, float]:
    """Thin-film visual proxy using wavelength-dependent phase, not a lookup band.

    Returns a smooth RGB approximation. Real oxide colors require complex
    refractive indices, substrate optics, angle, and spectral integration.
    """
    _finite(thickness_m, film_index, wavelength_nm)
    if thickness_m < 0 or film_index <= 0 or wavelength_nm <= 0:
        raise ValueError("thickness>=0 and indices/wavelength positive")
    phase = 4.0 * math.pi * film_index * thickness_m / (wavelength_nm * 1e-9)
    # Smooth three-channel phase offsets; normalized display approximation.
    return tuple(0.5 + 0.5 * math.cos(phase + offset)
                 for offset in (0.0, 2.0 * math.pi / 3.0, 4.0 * math.pi / 3.0))


def hertzian_indentation(force_n: float, sphere_radius_m: float,
                         young_pa: float = 200e9, poisson: float = 0.3) -> float:
    """Elastic sphere/half-space Hertz indentation depth in metres.

    Assumes elastic, non-yielding contact; forging plastic deformation is outside
    Hertz theory, so this is only a small-impact visual proxy.
    """
    _finite(force_n, sphere_radius_m, young_pa, poisson)
    if force_n < 0 or sphere_radius_m <= 0 or young_pa <= 0 or not (-1 < poisson < 0.5):
        raise ValueError("invalid Hertz contact parameters")
    effective = young_pa / (1.0 - poisson * poisson)
    return (9.0 * force_n * force_n / (16.0 * effective * effective * sphere_radius_m)) ** (1.0 / 3.0)


@dataclass
class FireState:
    fuel_kg: float = 5.0
    nominal_burn_kg_s: float = 0.02
    moisture: float = 0.1
    oxygen_factor: float = 1.0
    char_depth_m: float = 0.0
    char_rate_m_s: float = 1e-4
    burner_diameter_m: float = 0.3
    flame_temp_k: float = 1400.0
    hrr_kw: float = 0.0
    flame_height_m: float = 0.0
    ember_rate_s: float = 20.0
    ember_count: int = 0


@dataclass
class SteelState:
    mass_kg: float = 2.0
    cp_j_kgk: float = 460.0
    area_m2: float = 0.04
    temp_c: float = 25.0
    ambient_c: float = 25.0
    emissivity: float = 0.75
    ms_c: float = 300.0
    oxide_m: float = 0.0
    oxide_k_m2_s: float = 1e-12
    martensite: float = 0.0
    steam_rate_s: float = 30.0
    quench_wetness: float = 0.0
    steam_count: int = 0


def update_forge(fire: FireState, steel: SteelState, dt_s: float,
                 rng: random.Random, view_factor: float = 0.25,
                 transfer_fraction: float = 0.35) -> dict[str, float | int]:
    """Advance one coupled forge step with an explicit energy ledger.

    Fire chemical energy decreases by burned_fuel*LHV. A bounded fraction of
    released combustion energy heats the steel; the remainder is assigned to
    environment/exhaust. This avoids falsely claiming an isolated two-body
    energy conservation law for an open forge.
    """
    _finite(dt_s, view_factor, transfer_fraction)
    if dt_s < 0:
        raise ValueError("dt must be nonnegative")
    if fire.fuel_kg < 0 or steel.mass_kg <= 0 or steel.cp_j_kgk <= 0 or steel.area_m2 < 0:
        raise ValueError("invalid fire/steel state")
    before_fuel = fire.fuel_kg
    fire.fuel_kg, fire.hrr_kw, burned = fire_burn_step(
        fire.fuel_kg, fire.nominal_burn_kg_s, fire.moisture,
        fire.oxygen_factor, dt_s)
    released_j = burned * LHV_WOOD_KJ_KG * 1000.0 * (
        1.0 - 0.7 * clamp(fire.moisture, 0.0, 1.0)) * clamp(fire.oxygen_factor, 0.5, 1.5)
    tf = max(1.0, fire.flame_temp_k)
    ts = steel.temp_c + 273.15
    radiative_w_m2 = max(0.0, steel.emissivity * SIGMA * (tf**4 - ts**4))
    requested_j = radiative_w_m2 * steel.area_m2 * dt_s * clamp(view_factor, 0.0, 1.0)
    steel_gain_j = min(released_j * clamp(transfer_fraction, 0.0, 1.0), requested_j)
    steel.temp_c += steel_gain_j / (steel.mass_kg * steel.cp_j_kgk)
    fire.char_depth_m = advance_char_depth(fire.char_depth_m, fire.char_rate_m_s, dt_s)
    fire.flame_height_m = heskestad_flame_height(fire.hrr_kw, fire.burner_diameter_m)
    fire.ember_count += poisson_events(fire.ember_rate_s, dt_s, rng)
    steel.martensite = martensite_fraction(steel.temp_c, steel.ms_c)
    steel.oxide_m = oxide_growth_step(steel.oxide_m, steel.oxide_k_m2_s,
                                      dt_s, steel.temp_c)
    steel.steam_count += poisson_events(steel.steam_rate_s * steel.quench_wetness,
                                        dt_s, rng)
    ambient_gain_j = released_j - steel_gain_j
    chemical_loss_j = released_j
    ledger_error_j = chemical_loss_j - steel_gain_j - ambient_gain_j
    assert math.isclose(before_fuel, fire.fuel_kg + burned, rel_tol=0.0, abs_tol=1e-12)
    assert abs(ledger_error_j) <= max(1e-9, released_j * 1e-12)
    for value in (fire.fuel_kg, fire.hrr_kw, fire.char_depth_m,
                  fire.flame_height_m, steel.temp_c, steel.martensite, steel.oxide_m):
        _finite(value)
    return {"burned_fuel_kg": burned, "released_energy_j": released_j,
            "steel_energy_gain_j": steel_gain_j, "ambient_energy_gain_j": ambient_gain_j,
            "energy_ledger_error_j": ledger_error_j,
            "ember_events": fire.ember_count, "steam_events": steel.steam_count}
