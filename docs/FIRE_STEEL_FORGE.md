# FIRE, STEEL, and FORGE reduced-order environment family

This extension adds FIRE and STEEL as independently selectable environment
families and FORGE as their coupled interaction. They compose with SNOW,
VOLCANIC, SWAMP, CRYSTAL, and TUNDRA through shared frame timing, LOD,
render-facing state, and per-environment ledgers.

## Physical contracts and limitations

### FIRE
- Fuel ledger: (m_{fuel,0}=m_{fuel}(t)+m_{burned}(t)).
- Chemical-energy ledger: (E_{chemical,released}=E_{steel}+E_{ambient/exhaust})
  in the coupled forge step. The HRR uses kJ/kg × kg/s = kW.
- HRR is driven by a burn-rate input, moisture efficiency, oxygen factor,
  and lower heating value; fuel mass is consumed consistently with the same
  burn rate.
- Flame height uses the Heskestad correlation as a visual approximation;
  geometry and burner validity limits still apply.
- Hot-air refraction uses (n=1+K\rho), with ideal-gas density
  \(\rho=P/(R_{air}T)\). It is not the invalid expression (1+K P/T)
  without the gas constant/density conversion.
- Ember events are stochastic and seeded in tests. Particle count is not a
  conserved physical mass ledger.

### STEEL
- Lumped Newton cooling assumes uniform internal temperature. For thick
  workpieces, use a spatial conduction model instead.
- Martensite fraction uses a Koistinen-Marburger proxy; alloy composition,
  prior austenite, carbon content, and CCT/TTT diagrams are not modeled.
- Oxide thickness follows a parabolic law (x^2(t+dt)=x^2(t)+k_p dt).
  This avoids the dimensionally inconsistent extra multiplication by dt.
- Thin-film color is a smooth display approximation. Production spectral
  rendering needs complex refractive indices, substrate reflectance,
  incidence angle, and spectral integration.
- Hertz contact is elastic and is not a forging plasticity model.

### FORGE coupling
The fire loses chemical energy as fuel burns. A bounded radiative fraction
heats steel; the remainder leaves through convection, exhaust, radiation to
the surroundings, and unmodeled channels. Therefore the correct open-system
ledger is:
`E_chemical,released = ΔE_steel + E_ambient/exhaust`.
It is incorrect to assert conservation of only fire thermal energy plus steel
thermal energy while ignoring fuel chemical energy and the open boundary.
Quench steam is a visual event proxy; steam enthalpy and water mass are not
included in this minimal ledger.

## Video-facing state

At each fixed simulation step export:
- flame emissive RGB from blackbody color approximation;
- flame height and ember event count;
- char depth;
- heat-shimmer refractive index (camera-space warp amplitude/frequency remain
  renderer controls, not physical state);
- steel temperature, martensite proxy, oxide thickness/color;
- quench wetness and steam event count;
- forge radiative steel-energy gain and ambient/exhaust energy ledger.

Use runtime lighting and exposure. Do not bake sunlight, flame illumination,
or forge glow into albedo/base-color textures. Keep emissive material inputs
separate from scene lighting.

## LOD and determinism

Run the full coupled solver only inside the configured hero disc or forge
interaction zone. Outside it, use cached/LUT state and low-rate updates.
Keep stochastic event generation on a deterministic per-entity RNG stream;
do not seed from wall-clock time. Debug-static locks camera and wind but does
not disable physical temperature evolution.

## Reference implementation

- `tools/physics_video/aetherion_physics_fire_steel.py`
- `tests/test_fire_steel_forge.py`

The module is dependency-free Python 3.10+. Run from the repository root:

```sh
PYTHONPATH=tools/physics_video python -m unittest discover -s tests -p 'test_fire_steel_forge.py' -v
```

This is a reference solver/harness, not a GPU renderer or validated industrial
combustion/heat-treatment model. Test execution status must be recorded from CI
or a local run; writing these files alone is not a test pass.
