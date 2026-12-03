"""
Spherical rendering with cutaway view to see internal structure.

Cuts out a quarter of the sphere using clipping planes to reveal
the temperature distribution inside the mantle.
"""

# Data files are looked up next to this script; switch there so it runs from any directory.
import os as _os
_os.chdir(_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')))


from vtkmodules.vtkCommonDataModel import vtkStructuredGrid, vtkPlane
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkFiltersGeneral import vtkClipDataSet
from vtkmodules.vtkRenderingCore import (
    vtkRenderer,
    vtkRenderWindow,
    vtkRenderWindowInteractor,
    vtkDataSetMapper,
    vtkActor,
    vtkColorTransferFunction,
)
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleSwitch
import vtkmodules.vtkRenderingOpenGL2
from vtkmodules.util.numpy_support import numpy_to_vtk
import netCDF4 as nc
import numpy as np
import glob

from trame.app import get_server
from trame.ui.vuetify import SinglePageLayout
from trame.widgets import vtk as vtk_widgets
from trame.widgets import vuetify

print("Loading available timesteps...")

# Get all data files
nc_files = sorted(glob.glob("spherical*.nc"))
print(f"Found {len(nc_files)} timesteps")

# Load coordinate arrays from first file (same for all timesteps)
ds = nc.Dataset(nc_files[0])
lats = ds.variables['lat'][:]
lons = ds.variables['lon'][:]
radii = ds.variables['r'][:]
ds.close()

# Storage for VTK objects that will be updated
grid = None
clip1 = None
clip2 = None
data_min = None
data_max = None

def load_timestep(timestep):
    """Load data for a specific timestep and create grid"""
    global grid, clip1, clip2, data_min, data_max

    print(f"Loading timestep {timestep}: {nc_files[timestep]}")

    # Load data
    ds = nc.Dataset(nc_files[timestep])
    data = ds.variables['temperature'][:]
    ds.close()

    data_min = float(data.min())
    data_max = float(data.max())
    print(f"  Data range: {data_min:.1f} to {data_max:.1f}")

    # Create vtkStructuredGrid
    grid = vtkStructuredGrid()
    grid.SetDimensions(len(lons), len(radii), len(lats))

    points = vtkPoints()
    scalar_data = []

    print("  Converting to Cartesian coordinates...")
    for k, lat in enumerate(lats):
        for j, r in enumerate(radii):
            for i, lon in enumerate(lons):
                lat_rad = np.deg2rad(lat)
                lon_rad = np.deg2rad(lon)

                x = r * np.cos(lat_rad) * np.cos(lon_rad)
                y = r * np.cos(lat_rad) * np.sin(lon_rad)
                z = r * np.sin(lat_rad)

                points.InsertNextPoint(x, y, z)
                scalar_data.append(data[k, j, i])

    grid.SetPoints(points)

    # Add scalar data
    vtk_array = numpy_to_vtk(np.array(scalar_data))
    vtk_array.SetName("temperature")
    grid.GetPointData().SetScalars(vtk_array)

    return data_min, data_max

# Load initial timestep
print("\nLoading initial timestep...")
data_min, data_max = load_timestep(0)

print("Creating cutaway view with clipping planes...")

# Create first clipping plane (cut along X=0, remove negative X)
plane1 = vtkPlane()
plane1.SetOrigin(0, 0, 0)
plane1.SetNormal(1, 0, 0)  # Normal points in +X direction, removes -X side

clip1 = vtkClipDataSet()
clip1.SetInputData(grid)
clip1.SetClipFunction(plane1)
clip1.InsideOutOn()  # Keep the positive side
clip1.Update()

# Create second clipping plane (cut along Y=0, remove negative Y)
plane2 = vtkPlane()
plane2.SetOrigin(0, 0, 0)
plane2.SetNormal(0, 1, 0)  # Normal points in +Y direction, removes -Y side

clip2 = vtkClipDataSet()
clip2.SetInputConnection(clip1.GetOutputPort())
clip2.SetClipFunction(plane2)
clip2.InsideOutOn()  # Keep the positive side
clip2.Update()

print("Setting up visualization...")

# Create mapper and actor
mapper = vtkDataSetMapper()
mapper.SetInputConnection(clip2.GetOutputPort())
mapper.SetScalarRange(data_min, data_max)

# Color map
color_func = vtkColorTransferFunction()
color_func.AddRGBPoint(data_min, 0.0, 0.0, 1.0)        # Blue (cold)
color_func.AddRGBPoint((data_min + data_max) / 2, 0.0, 1.0, 0.0)  # Green
color_func.AddRGBPoint(data_max, 1.0, 0.0, 0.0)        # Red (hot)
mapper.SetLookupTable(color_func)

actor = vtkActor()
actor.SetMapper(mapper)

# Setup renderer
renderer = vtkRenderer()
renderer.AddActor(actor)
renderer.SetBackground(0.1, 0.1, 0.1)

# Position camera to see the cutaway
camera = renderer.GetActiveCamera()
camera.SetPosition(10000, 10000, 10000)  # View from outside at an angle
camera.SetFocalPoint(0, 0, 0)
camera.SetViewUp(0, 0, 1)
renderer.ResetCamera()

render_window = vtkRenderWindow()
render_window.AddRenderer(renderer)

render_window_interactor = vtkRenderWindowInteractor()
render_window_interactor.SetRenderWindow(render_window)
render_window_interactor.GetInteractorStyle().SetCurrentStyleToTrackballCamera()

# Create Trame server
server = get_server(client_type="vue2")
state, ctrl = server.state, server.controller

# State for controlling cutaway and timestep
state.clip_x = True
state.clip_y = True
state.timestep = 0
state.max_timestep = len(nc_files) - 1

def rebuild_clipping():
    """Rebuild clipping pipeline with current grid"""
    global clip1, clip2

    # Create first clipping plane
    clip1 = vtkClipDataSet()
    clip1.SetInputData(grid)
    clip1.SetClipFunction(plane1)
    clip1.InsideOutOn()
    clip1.Update()

    # Create second clipping plane
    clip2 = vtkClipDataSet()
    clip2.SetInputConnection(clip1.GetOutputPort())
    clip2.SetClipFunction(plane2)
    clip2.InsideOutOn()
    clip2.Update()

def update_cutaway(clip_x, clip_y, **kwargs):
    """Update which planes are active"""
    print(f"Update cutaway: X={clip_x}, Y={clip_y}")

    # Rebuild clipping pipeline
    if clip_x and clip_y:
        # Both planes active (quarter sphere)
        mapper.SetInputConnection(clip2.GetOutputPort())
    elif clip_x:
        # Only X plane (half sphere)
        mapper.SetInputConnection(clip1.GetOutputPort())
    elif clip_y:
        # Only Y plane (half sphere, different direction)
        clip_y_only = vtkClipDataSet()
        clip_y_only.SetInputData(grid)
        clip_y_only.SetClipFunction(plane2)
        clip_y_only.InsideOutOn()
        clip_y_only.Update()
        mapper.SetInputConnection(clip_y_only.GetOutputPort())
    else:
        # No clipping (full sphere)
        mapper.SetInputData(grid)

    ctrl.view_update()

def update_timestep(timestep, **kwargs):
    """Update visualization when timestep changes"""
    print(f"Updating to timestep {timestep}")

    # Load new data
    new_data_min, new_data_max = load_timestep(timestep)

    # Rebuild clipping pipeline with new grid
    rebuild_clipping()

    # Update mapper scalar range and color map
    mapper.SetScalarRange(new_data_min, new_data_max)

    color_func.RemoveAllPoints()
    color_func.AddRGBPoint(new_data_min, 0.0, 0.0, 1.0)
    color_func.AddRGBPoint((new_data_min + new_data_max) / 2, 0.0, 1.0, 0.0)
    color_func.AddRGBPoint(new_data_max, 1.0, 0.0, 0.0)
    mapper.SetLookupTable(color_func)

    # Apply current clipping state
    update_cutaway(state.clip_x, state.clip_y)

state.change("clip_x", "clip_y")(update_cutaway)
state.change("timestep")(update_timestep)

# UI
with SinglePageLayout(server) as layout:
    layout.title.set_text("Mantle Cutaway View - Internal Structure")

    with layout.toolbar:
        vuetify.VSpacer()
        vuetify.VSlider(
            label="Timestep",
            v_model=("timestep", 0),
            min=0,
            max=("max_timestep",),
            step=1,
            hide_details=True,
            style="max-width: 400px; margin-right: 20px;",
        )
        vuetify.VCheckbox(
            label="Clip X (remove -X half)",
            v_model=("clip_x", True),
            hide_details=True,
            dense=True,
        )
        vuetify.VCheckbox(
            label="Clip Y (remove -Y half)",
            v_model=("clip_y", True),
            hide_details=True,
            dense=True,
        )
        vuetify.VBtn("Reset Camera", click=lambda **kwargs: ctrl.view_reset_camera())

    with layout.content:
        view = vtk_widgets.VtkRemoteView(render_window, interactive_quality=80, interactive_ratio=1)
        ctrl.view_update = view.update
        ctrl.view_reset_camera = view.reset_camera

print("\n" + "="*60)
print("CUTAWAY VIEW READY")
print("="*60)
print(f"Loaded {len(nc_files)} timesteps")
print("\nYou should see a quarter sphere showing internal structure.")
print("- Blue = Cold temperatures")
print("- Green = Medium temperatures")
print("- Red = Hot temperatures")
print("\nControls:")
print("- Timestep slider: Navigate through time")
print("- Clip X checkbox: Toggle X-plane clipping")
print("- Clip Y checkbox: Toggle Y-plane clipping")
print("  - Both checked = Quarter sphere (deepest view)")
print("  - One checked = Half sphere")
print("  - None checked = Full sphere")
print("="*60 + "\n")

if __name__ == "__main__":
    server.start()
