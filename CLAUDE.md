# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Build Commands

**Linux (headless, no display):**
```bash
make Linux
./bin/FluidX3D
```

**Linux with X11 interactive graphics:**
```bash
make Linux-X11
./bin/FluidX3D
```

**macOS:**
```bash
make macOS
./bin/FluidX3D
```

**Clean:**
```bash
make clean
```

Object files land in `temp/`, binary in `bin/FluidX3D`. All `.cpp` files in `src/` must be compiled; add new ones to `makefile` manually.

There is no test suite. Validation is done visually or by running one of the reference setups in `setup.cpp`.

---

## Architecture

### Data flow

```
main() → main_physics() → main_setup()   [src/main.cpp]
                              ↓
              setup function in setup.cpp
              creates LBM object, fills flags/rho/u,
              calls lbm.run() or manual while-loop
                              ↓
         LBM_Domain::enqueue_stream_collide()  [src/lbm.cpp]
         LBM_Domain::finish_queue()
```

### Key source files

| File | Role |
|---|---|
| `src/defines.hpp` | **All compile-time flags** — lattice model, precision, physics extensions, graphics settings, cell-type bitmasks. Edit this to enable features. |
| `src/kernel.cpp` | **OpenCL kernel source as a C++ string** (`get_opencl_c_code()`). The entire LBM physics lives here; compiled at runtime on the GPU. |
| `src/lbm.hpp/cpp` | `LBM` (thin multi-GPU wrapper) and `LBM_Domain` (single-GPU domain). Owns all GPU buffers and kernel objects; dispatches kernels. |
| `src/opencl.hpp` | `Device`, `Kernel`, `Memory<T>` — thin wrappers over the OpenCL C++ API. |
| `src/setup.cpp` | All simulation setups (including `main_setup()`). Add new simulations here. |
| `src/units.hpp` | Physical ↔ LBM unit conversion helpers. |
| `src/shapes.cpp` | Geometry primitives (sphere, cylinder, STL import) used to set `flags`. |

### Kernel structure (inside `kernel.cpp`)

The OpenCL source is one large string that is preprocessed at runtime using the same `#define` flags from `defines.hpp` (passed via `-D` to `clBuildProgram`). The main kernels are:

| Kernel | Purpose |
|---|---|
| `kernel_initialize` | Set DDFs to equilibrium from initial `rho`/`u`. Called once. |
| `kernel_stream_collide` | **Core LBM step**: collision (SRT or TRT) + streaming in one fused pass. Called every time step. |
| `kernel_update_fields` | Recompute macroscopic `rho`, `u`, `T` from DDFs. Needed for graphics and some extensions. |
| `kernel_update_force_field` | Momentum-exchange force on `TYPE_S` cells; requires `FORCE_FIELD`. |
| `kernel_surface_0/1/2/3` | Four-stage free-surface LBM; requires `SURFACE`. |
| `kernel_update_moving_boundaries` | Propagate velocity of moving solids; requires `MOVING_BOUNDARIES`. |
| `kernel_integrate_particles` | IBM particle push; requires `PARTICLES`. |

**DDF storage**: DDFs (`fi`) are stored in a pull-streaming layout with FP16 compression (default `FP16S`). The `fpxx` typedef resolves to `ushort` (FP16) or `float` (FP32) based on defines.

### Physics extensions

Enable by uncommenting in `src/defines.hpp`. Each extension adds GPU memory and kernel branches:

- `VOLUME_FORCE` — global body force (pressure gradient). Required by `TEMPERATURE` and `PARTICLES`.
- `FORCE_FIELD` — per-cell force + force readback on solids (+12 B/cell).
- `EQUILIBRIUM_BOUNDARIES` — `TYPE_E` cells fix `rho`/`u` (non-reflecting inflow/outflow).
- `MOVING_BOUNDARIES` — `TYPE_S` cells with nonzero `u`.
- `SURFACE` — free-surface VOF-like LBM; marks cells `TYPE_F`/`TYPE_I`/`TYPE_G`.
- `TEMPERATURE` — thermal ADE extension (+32 B/cell FP32, +18 B/cell FP16); auto-enables `VOLUME_FORCE`.
- `SUBGRID` — Smagorinsky-Lilly LES; use at very high Re.
- `PARTICLES` — IBM coupling; single-GPU only; requires `VOLUME_FORCE`+`FORCE_FIELD` for 2-way coupling.

`BENCHMARK` **disables all extensions** and overrides everything in defines.hpp for clean throughput measurement.

### Cell type bitmasks (from `defines.hpp`)

```
TYPE_S 0b00000001  solid boundary (stationary or moving)
TYPE_E 0b00000010  equilibrium boundary
TYPE_T 0b00000100  temperature boundary
TYPE_F 0b00001000  fluid (free surface)
TYPE_I 0b00010000  interface (free surface)
TYPE_G 0b00100000  gas (free surface)
```

Set via `lbm.flags[n]` before `lbm.run()` or `lbm.enqueue_initialize()`.

### Adding a new simulation setup

1. Write a function `void my_setup()` in `src/setup.cpp`.
2. Call it from `main_setup()`.
3. Pattern:
   ```cpp
   LBM lbm(Nx, Ny, Nz, nu);          // or multi-GPU: LBM lbm(Nx,Ny,Nz, Dx,Dy,Dz, nu)
   // fill lbm.flags[], lbm.u[], lbm.rho[] on host
   lbm.run();                          // or manual loop below
   ```
   Manual loop when you need per-step readback:
   ```cpp
   lbm.enqueue_initialize(); lbm.finish_queue();
   while(lbm.get_t() < T_end) {
       lbm.enqueue_stream_collide();
       lbm.finish_queue();
   }
   ```

### Modifying kernels

All physics is in `src/kernel.cpp` (the OpenCL C string). Use the same `#ifdef` guards already present. After editing, a full recompile is required (`make clean && make <target>`). Use LSP / clangd for host-side C++; for the kernel string, grep for existing patterns.
