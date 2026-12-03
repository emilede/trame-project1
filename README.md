# Trame Thesis Campaigns

The first two visualization campaigns of a thesis on building scientific visualizations
with [Trame](https://kitware.github.io/trame/) and [VTK](https://vtk.org/). The third
campaign, an animated global wind map, lives in its own repository:
[Wind-Direction-Trame](https://github.com/emilede/Wind-Direction-Trame).

| Campaign | Folder | Data | Rendering |
|----------|--------|------|-----------|
| 1. Mantle convection | [`campaign1_mantle_convection`](campaign1_mantle_convection) | 3-D spherical mantle temperature (NetCDF, 10 timesteps) | GPU volume ray casting (`vtkOpenGLGPUVolumeRayCastMapper`) in a Trame app, compared with a plain VTK desktop window |
| 2. National weather | [`campaign2_national_weather`](campaign2_national_weather) | NOAA / NWS forecasts sampled across the US | Interpolated temperature surface (`vtkDelaunay2D`) shown with `VtkLocalView` |

[`archive/earthquake_warmup`](archive/earthquake_warmup) is an earlier exercise for learning
Trame (earthquake points and coastlines). It isn't part of the thesis.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Each campaign folder has its own README with data and run instructions. Scripts find their
data files relative to their own folder, so they can be launched from any directory.
