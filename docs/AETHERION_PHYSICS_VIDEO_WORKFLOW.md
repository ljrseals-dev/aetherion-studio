# Aetherion Studio: Reduced-Order Physics-to-Video Workflow

## Purpose and ownership

Aetherion Studio owns the model-driven production workflow that turns a scene brief into a traceable, testable physics-backed visual sequence. The workflow covers prompt interpretation, mathematical model selection, typed parameter generation, solver implementation, frame scheduling, renderer wiring, verification, and production packaging.

`game-engine-docs` remains a companion technical reference for reusable engine-facing physics documentation and reference implementations. It is not a substitute for Aetherion's prompt, planning, asset, and video-production orchestration.

This document specifies the Aetherion workflow. It does not claim that a generated plan, a procedural preview, or an image-model output is a physically validated simulation. Each artifact must state whether it is analytical, reduced-order, approximate, procedural, model-generated, or measured.

## Workflow stages and required artifacts

| Stage | Input | Required output | Gate |
|---|---|---|---|
| 0. Brief normalization | Natural-language request | Scene brief, chosen environment(s), target, constraints, unresolved assumptions | No hidden defaults for consequential physics |
| 1. Prompt compilation | Normalized brief | Versioned generation prompt and invocation manifest | Prompt records requested combinations and deviations |
| 2. Variable schema | Prompt + model catalog | Typed, ranged, unit-tagged schema with defaults and provenance | Every dimensional value has units |
| 3. Mathematical model | Schema + material/environment data | Equations, assumptions, valid domains, conservation ledger | Dimensional analysis and limiting cases pass |
| 4. Solver generation | Equations + selected numerical methods | Pure/testable solver modules and fixed-step update | Stability bounds and finite-state checks |
| 5. Frame orchestration | Solver state + video profile | Deterministic frame schedule, camera/LOD/events/motion blur | Simulation time is independent of render cadence |
| 6. Renderer integration | Frame state + assets | Engine-neutral render packet and engine adapter | Lighting remains runtime-driven; no baked sun |
| 7. Verification | Solvers + render packet | Unit, invariant, convergence, LOD, determinism, debug-static reports | Failed or unrun tests are never reported as passing |
| 8. Production packaging | Verified frames/assets | Sequence/video, manifests, prompt, parameter snapshot, hashes | Output provenance and limitations accompany deliverables |

## Project structure recommendation

Keep the workflow modular and align with the repository's existing package layout before adding paths. A target organization is:

```text
aetherion/
  workflows/
    physics_video/
      compiler.py
      schema.py
      model_registry.py
      solver_registry.py
      frame_scheduler.py
      verification.py
      provenance.py
  environments/
    snow/
    volcanic/
    swamp/
    crystal/
    tundra/
  prompts/
    reduced_order_physics_video.md
  docs/
    AETHERION_PHYSICS_VIDEO_WORKFLOW.md
    physics/
      conservation_ledgers.md
      numerical_methods.md
```

This is a proposed logical organization, not a claim that these files already exist. Preserve existing modules and naming conventions when implementing it.

## Invocation contract

A normalized invocation must include:

- `ENV`: one or more registered environments.
- `SOLVER`: explicit methods or `auto` with a recorded selection rationale.
- `VIDEO`: `REALTIME_60`, `REALTIME_30`, `CINEMATIC_24`, or `DEBUG_STATIC`.
- `LOD`: `HERO_DISC`, `DISTANCE_BLEND`, `CAMPFIRE_ZONE`, or `HERO_SHOT`.
- `DEBUG`: zero or more named checks.
- `LANGUAGE`: `python`, `cpp`, `hlsl`, `glsl`, `js`, or `pseudocode`.
- `ENGINE`: `unity`, `unreal`, `webgl`, or `none`.
- `SEED`: explicit deterministic seed for stochastic events.
- `UNITS`: SI internally; conversion only at input/output boundaries.
- `MODEL_REVISION`: physics-model and prompt schema versions.

The compiler must reject unknown names and malformed ranges. It may select a nearest physically consistent variant only if it records the requested combination, deviation, reason, and replacement.

## Global video and simulation model

Use a fixed simulation step independent of presentation frame rate. For a video profile with output frame rate (f_v), choose a simulation step (h) that divides the frame interval or use a deterministic accumulator. Do not use variable render Δt directly in the physical integrator.

- REALTIME_60: output interval (1/60) s.
- REALTIME_30: output interval (1/30) s.
- CINEMATIC_24: output interval (1/24) s; 180-degree shutter gives exposure duration (t_e=(180/360)/24=1/48) s.
- DEBUG_STATIC: locked camera, zero wind, deterministic temperature sweep, NaN/Inf traps.

For constant-velocity motion, approximate motion-blur distance as (L_b=|v|t_e). Convert to pixels using the camera projection and depth; do not label world-space metres as pixels.

For each world point (p), compute distance (d=\|p-c_{cam}\|). The supplied distance blend is:

[
w_{lod}=\operatorname{clamp}\left(\frac{r_{hero}k_{lod}-d}{r_{hero}k_{lod}},0,1\right)
]

This is continuous at the outer radius but has a slope discontinuity there. If smoother transitions are needed, apply smoothstep to the normalized blend and test both endpoint values and derivative behavior.

The expensive simulation domain must be spatially bounded. For a circular hero region, its area is at most (\pi r_{hero}^2). A renderer may still process cheap far-field instances, but it must not silently run hero-cost solvers across the entire map.

## Environment conservation ledgers

Every environment declares what is conserved, what crosses the modeled boundary, and what is intentionally removed from the state.

### SNOW

Water-volume ledger:

[
V_{in}=V_{snow}+V_{nodes}+V_{drips}+V_{trails}+V_{runoff}+V_{evaporated}
]

Energy ledger:

[
E_{absorbed}+E_{boundary,in}=\Delta U+E_{latent}+E_{conducted}+E_{radiated}+E_{boundary,out}
]

For a layer initially below freezing, energy per unit area to warm and melt is:

[
Q_A=\rho_s d\left(c_{ice}(0-T_i)+L_f\right)
]

A melt-time estimate (t=Q_A/q''_{net}) is valid only for positive, approximately constant net heat flux. Then (t\propto d) only while density, initial temperature, and net flux remain fixed. Sunlight is a runtime lighting/energy input, never baked into textures.

### VOLCANIC

Declare separate energy and material ledgers:

[
E_{in}=\Delta U+E_{radiated}+E_{conducted}+E_{convected}+E_{phase}
]

[
M_{lava,in}=M_{lava,domain}+M_{lava,out}+M_{solidified}
]

[
M_{gas,in}=M_{gas,domain}+M_{gas,out}
]

A radial field such as (q(r)=q_0/(1+(r/R)^2)) is a spatial intensity profile, not automatically a finite total-power source: its 2-D area integral diverges logarithmically without a finite support/cutoff or a different kernel. If (Q_0) is total power, use a normalized finite-support kernel (q(r)=Q_0 K(r)/\int_\Omega K\,dA). Record the domain Ω and normalization. Do not claim (r\propto\sqrt{Q_0}) unless the selected threshold model mathematically yields it.

Lava flow in this reduced-order system is a visual/material transport approximation, not a general Navier–Stokes solution. Ember counts are stochastic; ember mass/energy accounting is optional only when explicitly treated as visual particles outside the physical material ledger.

### SWAMP

Gas and liquid ledgers must include bubble state, dissolved gas if modeled, emitted gas, and outflow:

[
V_{gas,in}=V_{bubbles}+V_{gas,out}+V_{dissolved}
]

[
V_{water,in}=V_{water,domain}+V_{water,out}+V_{evaporated}
]

Tate's-law detachment estimate (m_d\approx2\pi r_c\gamma/g) is a quasi-static contact-line approximation; actual detachment depends on geometry and wetting. Stokes velocity (v=2(\rho_l-\rho_g)gr^2/(9\mu)) is valid only for small Reynolds number and approximately spherical bubbles. The solver must calculate/check the regime and flag invalid use.

### CRYSTAL

Mineral mass ledger:

[
M_{dissolved,in}=M_{solution}+M_{deposited}+M_{out}
]

Water ledger:

[
V_{in}=V_{film}+V_{drips}+V_{out}+V_{evaporated}
]

Normal-incidence Fresnel reflectance is (R=((n_1-n_2)/(n_1+n_2))^2). At oblique incidence use polarization-resolved Fresnel equations or a clearly identified approximation. Birefringence requires optic-axis orientation and polarization/ray state; a scalar index pair is only a visual approximation and must not be represented as a complete uniaxial crystal solution. Caustics may be screen-space approximations, not energy-conserving ray transport unless explicitly verified.

### TUNDRA

Water/ice ledger:

[
V_{water,in}+V_{melt}=V_{liquid}+V_{ice}+V_{runoff}+V_{evaporated}
]

Soil/ice volume change must be accounted as deformation, not created mass. A frost-heave pressure proxy is not a complete soil-mechanics model; soil permeability, pore pressure, overburden, freezing-front motion, and water supply are needed for a stronger model. State assumptions and limit claims accordingly.

## Numerical-method selection

- Closed form: use where the equation and domain are known and stable.
- Bisection/regula falsi: bracketed scalar roots; retain a valid sign-changing bracket.
- Secant/Newton/Steffensen: require safeguards, finite-difference/derivative policy, iteration cap, and fallback to a bracketed method.
- Euler: only for simple, stable, low-cost effects with explicit step-size limits.
- Semi-implicit: suitable for selected dissipative/force systems; document the state update order.
- RK2/RK4: use for smooth ODEs; event thresholds still require crossing detection/interpolation.
- Event-driven: deterministic event ordering and seed; never lose or double-count transferred volume.
- Graph accumulation: transfer from source before crediting destination; use a single ownership rule for each volume parcel.
- LUT: include domain, sample spacing, interpolation method, error bound, and out-of-domain behavior.

Every solver contract includes units, preconditions, outputs, invariant, error/fallback behavior, and numerical tolerance. Every solver is independently unit-testable.

## Per-frame contract

Each output frame consumes an immutable frame packet:

```text
FramePacket:
  frame_index, t_video, dt_video, dt_sim
  camera_position, camera_rotation, projection
  in_hero_zone(point)
  lod_blend(point)
  wind_active, wind_vector
  wetness(point, t)
  motion_blur_world(point) and projected_blur_pixels(point)
  drip_events, ember_events, bubble_events
  environment_state_snapshot
  runtime_sun_direction, runtime_sun_intensity
  debug_flags, deterministic_seed
```

Frame update order:

1. Advance fixed-step physics substeps until simulation time reaches the frame boundary.
2. Apply source terms and boundary fluxes.
3. Integrate states and detect threshold crossings.
4. Transfer material parcels exactly once; update conservation ledgers.
5. Update far-field/LUT state and blend with hero state.
6. Evaluate camera, wind, wetness, event payloads, and shutter exposure.
7. Assert conservation tolerances and finite state when enabled.
8. Emit render packet; renderer evaluates dynamic lighting.

Conservation comparisons use absolute plus relative tolerance, for example (|a-b|\le\epsilon_{abs}+\epsilon_{rel}\max(|a|,|b|)). Exact floating-point equality is not a valid general assertion.

## Verification matrix

Required tests:

- Unit tests for every solver and its invalid-domain behavior.
- Conservation tests for each declared mass/energy ledger over many steps.
- LOD continuity at inner/outer boundaries and hero-area budget independent of map size.
- Melt scaling with fixed density, temperature, and net flux; verify linear depth scaling only under those fixed conditions.
- Fresnel equal-index limit (R\rightarrow0).
- Debug-static 10,000-frame run with fixed camera, zero wind, deterministic input, and finite-state checks.
- Determinism: same seed + same inputs + same build produce equivalent event/state traces within declared tolerance.
- Convergence: reduce integration step and verify the solution approaches a stable reference for applicable solvers.
- NO_BAKE: asset/material audit confirms no baked sun term; sun direction/intensity are runtime uniforms.
- Performance: report hero-region work count and far-field work separately; never infer flat cost without measurement.

A test is PASS only when executed and its output is retained. Mark tests NOT RUN when no execution environment was used. A generated code listing is not a test result.

## Renderer wiring

Engine-neutral adapter:

```text
plan = compile_prompt(brief, invocation)
schema = validate_schema(plan.variables)
models = select_models(plan.environments, plan.solvers)
solver_state = initialize(models, schema, seed)
for frame in frame_schedule(video_profile):
    state = fixed_step_update(solver_state, frame.simulation_boundary)
    assert_enabled_invariants(state)
    packet = build_frame_packet(state, frame, camera, lod, runtime_lighting)
    renderer.submit(packet)
package(sequence, prompt, schema, model_versions, test_report, hashes)
```

- Unity: run fixed simulation in a deterministic update/manager; send state via structured buffers/compute buffers; use URP/HDRP runtime lights and volumetric features. Keep physics Δt independent from render Update.
- Unreal: use a subsystem or fixed-step component; expose parameters through data assets/material instances; use Niagara for visual particles while maintaining authoritative event/material ledgers outside Niagara.
- WebGL: use fixed-step accumulator with bounded catch-up; Web Workers for CPU solvers where supported; WebGL/WebGPU shader work for rendering only; keep deterministic seeds and precision policy explicit.
- none: export engine-neutral JSON frame packets and reference PNG/EXR sequences.

## Provenance manifest

Every generated project stores:

- original user brief and normalized prompt;
- prompt template version and model identifier/revision;
- environment/solver/video/LOD/debug invocation;
- schema with units and selected defaults;
- equations, assumptions, valid domains, and deviations;
- source revision and generated code hashes;
- random seed and numerical precision;
- test command, exact output, and PASS/FAIL/NOT RUN status;
- renderer/engine version and runtime settings;
- output frame/video hashes.

## Acceptance definition

The workflow is accepted only when it can compile a prompt into the five required artifacts (schema, solvers, frame loop, tests, wiring), preserve the provenance manifest, reject or flag physically inconsistent requests, and run the generated tests in the configured environment. Image-only output is a concept reference, not evidence that the solver or renderer executed.


## FIRE / STEEL / FORGE extension

The environment matrix now includes FIRE, STEEL, and their coupled FORGE zone. See [FIRE_STEEL_FORGE.md](FIRE_STEEL_FORGE.md) for equations, assumptions, ledgers, frame-facing outputs, and verification commands. The runnable reference implementation and tests are linked from the repository README. The forge ledger includes fuel chemical energy and ambient/exhaust transfer; it does not assert a closed two-body energy system for an open flame.
