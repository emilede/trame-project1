# Campaign 1: Mantle Convection

Volume rendering of a 3-D mantle-convection simulation (temperature on a spherical
lat × radius × lon grid of 180 × 201 × 360, radius 3485–6371 km, 10 timesteps).

## Files

| File | Purpose |
|------|---------|
| `app.py` | Trame app: GPU volume rendering, variable/timestep selection, animation, camera presets, temperature range filter |
| `vtk_desktop.py` | The same pipeline in a plain VTK window, no web server: the performance baseline |
| `NOTES.md` | Why spherical data is rendered on a Cartesian grid (VTK data types vs. GPU volume mappers) |
| `prototypes/` | Exploratory scripts: spherical structured grids, cutaway views, minimal tests |

## Data

Put `spherical001.nc` … `spherical010.nc` in this folder (they are gitignored because each
is about 400 MB). They come from `mantle01.tgz`.

<!-- TODO: add where mantle01.tgz comes from (source and citation) -->

## Running

```bash
python campaign1_mantle_convection/app.py           # Trame app in the browser
python campaign1_mantle_convection/vtk_desktop.py   # desktop VTK window

# Benchmark: 30 s of cycling timesteps, then print FPS statistics and exit
BENCH=1 python campaign1_mantle_convection/app.py
BENCH=1 python campaign1_mantle_convection/vtk_desktop.py
```

Both print `[STARTUP]` timing marks (imports, VTK setup, first frame).
