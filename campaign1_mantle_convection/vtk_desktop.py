
# Data files are looked up next to this script; switch there so it runs from any directory.
import os as _os
_os.chdir(_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)))))

import time as _time
_T0 = _time.perf_counter()
def _mark(label):
    print(f"[STARTUP] {label}: {(_time.perf_counter() - _T0) * 1000:.1f} ms")

from vtkmodules.vtkCommonDataModel import vtkImageData, vtkPiecewiseFunction
from vtkmodules.vtkRenderingCore import (
    vtkRenderer,
    vtkRenderWindow,
    vtkRenderWindowInteractor,
    vtkColorTransferFunction,
    vtkVolume,
)
from vtkmodules.vtkRenderingVolumeOpenGL2 import vtkOpenGLGPUVolumeRayCastMapper
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleSwitch
from vtkmodules.vtkCommonCore import vtkObject
import vtkmodules.vtkRenderingOpenGL2
from vtkmodules.vtkCommonDataModel import vtkStructuredGrid
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.util.numpy_support import numpy_to_vtk
import netCDF4 as nc
import numpy as np
import glob
import time
import os
import sys

_mark("imports done")

# Benchmark mode: BENCH=1 runs 30s of continuous camera rotation and reports FPS stats
BENCH = os.environ.get("BENCH", "0") == "1"
BENCH_SAMPLES = 30
fps_samples = []

if BENCH:
    vtkObject.GlobalWarningDisplayOff()

# ============ CONFIG (edit these to match the Trame settings for screenshot comparison) ============
# Mirrors the controls available in the Trame UI (mantle_visualization.py).
TIMESTEP = 0  # 0..100 (101 NetCDF files)
VARIABLE = "temperature"  # one of: temperature, temperature anomaly, thermal conductivity,
                          #         thermal expansivity, spin transition-induced density anomaly
TEMP_MIN = 2367.5  # None = use the data minimum (no lower clip)
TEMP_MAX = 3607.3  # None = use the data maximum (no upper clip)
CAMERA = "default"  # "default" | "front" | "side" | "top" | "bottom"

# FPS tracking
last_time = time.time()
frame_count = 0
fps_display = None
_first_frame_logged = False
_first_update_logged = False

def report_fps_stats():
    arr = np.array(fps_samples)
    print(f"\n[BENCH] FPS over {len(arr)} samples ({len(arr)}s of cycling timesteps):")
    print(f"  samples: {[round(x, 2) for x in fps_samples]}")
    print(f"  mean = {arr.mean():.2f}")
    print(f"  std  = {arr.std(ddof=1):.2f}")
    print(f"  min  = {arr.min():.2f}")
    print(f"  max  = {arr.max():.2f}")

def update_fps(obj, event):
    """Update FPS counter"""
    global last_time, frame_count, _first_frame_logged
    if not _first_frame_logged:
        _mark("first frame rendered")
        _first_frame_logged = True
        # Reset window so first sample isn't polluted by startup time
        last_time = time.time()
        frame_count = 0
        return
    frame_count += 1
    now = time.time()
    if now - last_time >= 1.0:
        fps = frame_count / (now - last_time)
        print(f"FPS: {fps:.1f}")
        if BENCH:
            fps_samples.append(fps)
            if len(fps_samples) >= BENCH_SAMPLES:
                report_fps_stats()
                sys.exit(0)
        frame_count = 0
        last_time = now

_bench_step = 0

def benchmark_step(obj, event):
    """Cycle timesteps back-to-back during benchmark."""
    global _bench_step
    _bench_step = (_bench_step + 1) % len(nc_files)
    update_visualization(timestep=_bench_step, variable=VARIABLE,
                         temp_min=TEMP_MIN, temp_max=TEMP_MAX)

nc_files = sorted(glob.glob("spherical*.nc"))

# Setup renderer
renderer = vtkRenderer()
renderer.SetBackground(0.1, 0.1, 0.1)

render_window = vtkRenderWindow()
render_window.AddRenderer(renderer)
render_window.SetSize(1280, 720)
render_window.SetWindowName("Mantle Convection Visualization - Pure VTK")
render_window.AddObserver("EndEvent", update_fps)

render_window_interactor = vtkRenderWindowInteractor()
render_window_interactor.SetRenderWindow(render_window)
render_window_interactor.GetInteractorStyle().SetCurrentStyleToTrackballCamera()

# Volume mapper and actor
volume_mapper = vtkOpenGLGPUVolumeRayCastMapper()
volume_mapper.SetSampleDistance(0.5)
volume = vtkVolume()
volume.SetMapper(volume_mapper)

# Transfer functions
color_func = vtkColorTransferFunction()
opacity_func = vtkPiecewiseFunction()
renderer.AddVolume(volume)
_mark("vtk setup done")


def read_data(timestep, variable):
    """Load data from NetCDF and convert to VTK format"""
    filename = nc_files[timestep]
    ds = nc.Dataset(filename)

    # Get the coordinate arrays
    lats = ds.variables['lat'][:]      # 180 values: -90 to 90 degrees
    lons = ds.variables['lon'][:]      # 360 values: 0 to 360 degrees
    radii = ds.variables['r'][:]       # 201 values: 3485 to 6371 km

    # Get the data we want to visualize (e.g., temperature)
    data = ds.variables[variable][:]   # Shape: (180, 201, 360)

    ds.close()

    if not BENCH:
        print(f"Data shape: {data.shape}")
        print(f"Data range: {data.min()} to {data.max()}")
        print(f"Coordinate ranges:")
        print(f"  Lat: {lats.min()} to {lats.max()}")
        print(f"  Lon: {lons.min()} to {lons.max()}")
        print(f"  Radius: {radii.min()} to {radii.max()}")

    return data, lats, lons, radii

def create_vtk_grid_cartesian(data, lats, lons, radii):

    from vtkmodules.util.numpy_support import numpy_to_vtk

    image_data = vtkImageData()

    # Set dimensions: (lon, radius, lat)
    image_data.SetDimensions(len(lons), len(radii), len(lats))
    image_data.SetSpacing(1, 1, 1)  # Simple spacing for now

    # Reorder data to match VTK's expected order (lon, radius, lat)
    flat_data = data.transpose(2, 1, 0).flatten()

    # Convert to VTK array
    vtk_array = numpy_to_vtk(flat_data)
    vtk_array.SetName("scalars")
    image_data.GetPointData().SetScalars(vtk_array)

    return image_data

def load_and_convert_data(timestep, variable):
    # Read the raw data
    data, lats, lons, radii = read_data(timestep, variable)

    vtk_data = create_vtk_grid_cartesian(data, lats, lons, radii)

    # Return VTK data and data range for color mapping
    return vtk_data, data.min(), data.max()

def update_visualization(timestep, variable, temp_min=None, temp_max=None):
    """Update the visualization when timestep or variable changes"""

    # Load data using Cartesian (GPU mapper requires vtkImageData)
    vtk_data, data_min, data_max = load_and_convert_data(timestep, variable)

    # Set data on the existing volume_mapper
    volume_mapper.SetInputData(vtk_data)

    # Use clipped range or full range
    clip_min = temp_min if temp_min is not None else data_min
    clip_max = temp_max if temp_max is not None else data_max

    # Update transfer functions
    color_func.RemoveAllPoints()
    opacity_func.RemoveAllPoints()

    # Simple color map (blue to red) - using clipped range
    color_func.AddRGBPoint(clip_min, 0.0, 0.0, 1.0)
    color_func.AddRGBPoint((clip_min + clip_max) / 2, 0.0, 1.0, 0.0)
    color_func.AddRGBPoint(clip_max, 1.0, 0.0, 0.0)

    # Opacity ramp - hide values outside clipped range.
    # Relative epsilon keeps the LUT texture within OpenGL's 16384 cap on macOS.
    span = max(clip_max - clip_min, 1e-6)
    eps = span * 0.001
    opacity_func.AddPoint(data_min, 0.0)
    opacity_func.AddPoint(clip_min, 0.0)
    opacity_func.AddPoint(clip_min + eps, 0.0)
    opacity_func.AddPoint((clip_min + clip_max) / 2, 0.1)
    opacity_func.AddPoint(clip_max - eps, 0.8)
    opacity_func.AddPoint(clip_max, 0.0)
    opacity_func.AddPoint(data_max, 0.0)

    volume.GetProperty().SetColor(color_func)
    volume.GetProperty().SetScalarOpacity(opacity_func)

    global _first_update_logged
    if not _first_update_logged:
        _mark("first data load done")
        _first_update_logged = True

    render_window.Render()


# Load initial data using CONFIG values
print(f"Loading initial data (timestep={TIMESTEP}, variable='{VARIABLE}')...")
update_visualization(
    timestep=TIMESTEP,
    variable=VARIABLE,
    temp_min=TEMP_MIN,
    temp_max=TEMP_MAX,
)


def apply_camera_preset(name):
    """Match the Trame camera-preset buttons (front/side/top/bottom) so screenshots align."""
    cam = renderer.GetActiveCamera()
    if name == "front":
        cam.SetPosition(0, 0, 1)
        cam.SetFocalPoint(0, 0, 0)
        cam.SetViewUp(0, 1, 0)
    elif name == "side":
        cam.SetPosition(1, 0, 0)
        cam.SetFocalPoint(0, 0, 0)
        cam.SetViewUp(0, 1, 0)
    elif name == "top":
        cam.SetPosition(0, 1, 0)
        cam.SetFocalPoint(0, 0, 0)
        cam.SetViewUp(0, 0, -1)
    elif name == "bottom":
        cam.SetPosition(0, -1, 0)
        cam.SetFocalPoint(0, 0, 0)
        cam.SetViewUp(0, 0, 1)
    renderer.ResetCamera()


apply_camera_preset(CAMERA)

# Exact camera params copied from a Trame run (overrides the preset).
# Comment these out to use only the preset above.
_cam = renderer.GetActiveCamera()
_cam.SetPosition(120.5107, 174.482, 552.1296)
_cam.SetFocalPoint(175.5477, 66.4284, 96.9923)
_cam.SetViewUp(0.0047, 0.9731, -0.2305)

# Start the visualization
print("Starting visualization...")
print("Rotate: Left-click and drag")
print("Zoom: Scroll wheel or right-click and drag")
print("Pan: Middle-click and drag")
print("Close window to exit")

render_window.Render()
render_window_interactor.Initialize()

if BENCH:
    print(f"[BENCH] Starting {BENCH_SAMPLES}s benchmark (cycling timesteps)...")
    render_window_interactor.AddObserver("TimerEvent", benchmark_step)
    render_window_interactor.CreateRepeatingTimer(1)

render_window_interactor.Start()
