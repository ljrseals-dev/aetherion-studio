# Aetherion Studio — FIRE × STEEL × FORGE generator contract

Use this extension with `prompts/REDUCED_ORDER_PHYSICS_VIDEO_GENERATOR.md`.
Add FIRE and STEEL as independent environments and FORGE as their coupled
blend. Preserve the existing SNOW, VOLCANIC, SWAMP, CRYSTAL, and TUNDRA
contracts and shared video pipeline.

## Environment declarations

### FIRE
Fuel mass (kg), nominal burn rate (kg/s), moisture [0,1], oxygen factor
[0.5,1.5], lower heating value (kJ/kg), heat-release rate (kW), burner
diameter (m), flame height (m), flame temperature (K), char depth/rate (m,
m/s), hot-air refractive index (dimensionless), ember rate (1/s), ember
lifetime (s), soot optical depth (dimensionless), smoke velocity (m/s),
wind coupling [0,1], emissive radiance (cd/m² or explicitly display-relative).

Required ledgers:
- fuel: initial fuel = remaining fuel + cumulative burned fuel;
- combustion energy: released chemical energy = steel heat gain + ambient/
  exhaust energy in the open forge model.

### STEEL
Steel mass (kg), heat capacity (J/kg/K), conductivity (W/m/K), area (m²),
emissivity [0,1], temperature (°C), ambient temperature (°C), austenite
thresholds (°C), martensite start (°C), quench coefficient (W/m²/K), oxide
thickness (m), parabolic oxidation constant (m²/s), quench wetness [0,1],
steam rate (1/s), spark rate (1/s), impact force (N), contact radius (m).

Required ledgers/invariants:
- lumped thermal energy change equals integrated boundary heat transfer;
- martensite fraction remains [0,1] and increases monotonically as T falls;
- oxide thickness is nondecreasing for active oxidation.

### FORGE blend
- Combustion releases energy from fuel chemical potential.
- A bounded radiative/convective transfer fraction heats steel.
- The untransferred released energy is assigned to ambient/exhaust.
- Quench steam is emitted only from a wet quench interaction and is a visual
  event proxy unless water mass/enthalpy are explicitly tracked.
- Do not claim isolated fire+steel energy conservation while omitting fuel,
  exhaust, ambient exchange, or steam enthalpy.

## Solver constraints
- HRR units: kJ/kg × kg/s = kW.
- Ideal-gas hot-air refractivity: n=1+K*rho, rho=P/(R_specific*T).
- Parabolic oxide growth: x_new=sqrt(x_old² + kp*dt).
- Use exact exponential Newton cooling for constant lumped parameters.
- Use seeded Poisson events; tests must not depend on unseeded global RNG.
- Blackbody RGB is an appearance approximation, not spectral radiometry.
- Hertz contact is elastic; do not call it a plastic forging solver.
- Steel oxide interference is not birefringence; metals are opaque.

## Required outputs
Emit schema, isolated solvers, fixed-step FIRE/STEEL/FORGE frame update,
fuel and energy ledgers, deterministic tests, LOD budget, debug-static 10⁴
frame finite checks, NO_BAKE assertion, and Unity/Unreal/WebGL wiring.
Flag missing alloy/process data rather than inventing metallurgy parameters.
