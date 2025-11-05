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
import vtkmodules.vtkRenderingOpenGL2
from vtkmodules.vtkCommonDataModel import vtkStructuredGrid
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.util.numpy_support import numpy_to_vtk
import netCDF4 as nc
import numpy as np
import glob
import asyncio

from trame.app import get_server
from trame.ui.vuetify import SinglePageLayout
from trame.widgets import vtk as vtk_widgets
from trame.widgets import vuetify
import time

last_time = time.time()
frame_count = 0

def update_fps():
    global last_time, frame_count
    frame_count += 1
    now = time.time()
    if now - last_time >= 1.0:
        fps = frame_count / (now - last_time)
        state.fps = round(fps, 1)
        ctrl.update_fps_display()
        frame_count = 0
        last_time = now

def on_end_render(caller, event):
    update_fps()


nc_files = sorted(glob.glob("spherical*.nc"))

# setup renderer
renderer = vtkRenderer()
render_window = vtkRenderWindow()
render_window.AddRenderer(renderer)
render_window.AddObserver("EndEvent", on_end_render)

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
renderer.SetBackground(0.1, 0.1, 0.1)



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
    
    # Now we need to decide: do we want to properly convert to spherical,
    # or start simple with a rectangular grid?
    
    # For now, let's just see what the data values look like:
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

def create_vtk_grid_spherical(data, lats, lons, radii):
    
    # Create structured grid
    grid = vtkStructuredGrid()
    grid.SetDimensions(len(lons), len(radii), len(lats))
    
    # Create points for spherical → Cartesian conversion
    points = vtkPoints()
    scalar_data = []
    
    # Loop through grid: lat (Z), radius (Y), lon (X)
    for k, lat in enumerate(lats):
        for j, r in enumerate(radii):
            for i, lon in enumerate(lons):
                # Convert spherical to Cartesian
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
    vtk_array.SetName("scalars")
    grid.GetPointData().SetScalars(vtk_array)
    
    return grid

def load_and_convert_data(timestep, variable, use_spherical=False):
    # Read the raw data
    data, lats, lons, radii = read_data(timestep, variable)
    
    # Choose conversion method
    if use_spherical:
        vtk_data = create_vtk_grid_spherical(data, lats, lons, radii)
    else:
        vtk_data = create_vtk_grid_cartesian(data, lats, lons, radii)
    
    # Return VTK data and data range for color mapping
    return vtk_data, data.min(), data.max()

def update_visualization(timestep, variable, **kwargs):
    """Update the visualization when timestep or variable changes"""

    # Load data using Cartesian (GPU mapper requires vtkImageData)
    vtk_data, data_min, data_max = load_and_convert_data(timestep, variable, use_spherical=False)

    # Set data on the existing volume_mapper
    volume_mapper.SetInputData(vtk_data)

    # Update state with actual data range
    state.data_min = float(data_min)
    state.data_max = float(data_max)

    # Initialize temp_min/max if not set
    if state.temp_min is None:
        state.temp_min = float(data_min)
    if state.temp_max is None:
        state.temp_max = float(data_max)

    # Use clipped range or full range
    clip_min = state.temp_min if state.temp_min is not None else data_min
    clip_max = state.temp_max if state.temp_max is not None else data_max

    # Update transfer functions
    color_func.RemoveAllPoints()
    opacity_func.RemoveAllPoints()

    # Simple color map (blue to red) - using clipped range
    color_func.AddRGBPoint(clip_min, 0.0, 0.0, 1.0)
    color_func.AddRGBPoint((clip_min + clip_max) / 2, 0.0, 1.0, 0.0)
    color_func.AddRGBPoint(clip_max, 1.0, 0.0, 0.0)

    # Opacity ramp - hide values outside clipped range
    opacity_func.AddPoint(data_min, 0.0)  # Fully transparent at data min
    opacity_func.AddPoint(clip_min, 0.0)  # Transparent until clip min
    opacity_func.AddPoint(clip_min + 0.01, 0.0)  # Start showing
    opacity_func.AddPoint((clip_min + clip_max) / 2, 0.1)
    opacity_func.AddPoint(clip_max - 0.01, 0.8)
    opacity_func.AddPoint(clip_max, 0.0)  # Hide above clip max
    opacity_func.AddPoint(data_max, 0.0)  # Fully transparent at data max

    volume.GetProperty().SetColor(color_func)
    volume.GetProperty().SetScalarOpacity(opacity_func)

    ctrl.view_update()

# Available variables for the dropdown
variables = [
    "temperature",
    "temperature anomaly",
    "thermal conductivity",
    "thermal expansivity",
    "spin transition-induced density anomaly",
]

# Create server AFTER VTK setup
server = get_server(client_type="vue2")
state, ctrl = server.state, server.controller
state.fps = 0.0


# Initialize state
state.timestep = 0
state.variable = "temperature"
state.max_timestep = len(nc_files) - 1
state.drawer = True  # Control panel visibility
state.temp_min = None  # Will be set after first data load
state.temp_max = None
state.data_min = 0  # Actual data range
state.data_max = 1000
state.is_playing = False  # Animation control
state.animation_speed = 1.0  # Steps per second
state.loop_animation = True

# Connect state changes to update function
state.change("timestep", "variable")(update_visualization)
state.change("temp_min", "temp_max")(update_visualization)

@ctrl.add("update_fps_display")
def update_fps_display():
    state.dirty("fps")

# UI Layout
with SinglePageLayout(server) as layout:
    layout.title.set_text("Mantle Convection Visualization")
    layout.icon.click = lambda: setattr(state, 'drawer', not state.drawer)

    with layout.toolbar:
        vuetify.VSpacer()
        vuetify.VSelect(
            label="Variable",
            v_model=("variable", "temperature"),
            items=("variables", variables),
            hide_details=True,
            style="max-width: 300px",
        )
        vuetify.VSpacer()
        vuetify.VChip(
            text_color="white",
            color="deep-purple accent-4",
            small=True,
            children=["FPS: {{ fps }}"],
        )
        vuetify.VSpacer()
        vuetify.VSlider(
            label="Timestep",
            v_model=("timestep", 0),
            min=0,
            max=("max_timestep",),
            step=1,
            hide_details=True,
            style="max-width: 400px",
        )

    with layout.content:
        # Control Panel Drawer
        with vuetify.VNavigationDrawer(
            v_model=("drawer", True),
            width=350,
            absolute=True,
            temporary=True,
            hide_overlay=True,
            
            style="z-index: 1;",
        ):
            vuetify.VCardTitle("Control Panel")
            vuetify.VDivider()

            # Temperature Range Filtering Section
            with vuetify.VCard(flat=True, style="padding: 16px;"):
                vuetify.VCardSubtitle("Temperature Range Filter", classes="px-0 pb-2")

                vuetify.VSlider(
                    label="Min Temperature",
                    v_model=("temp_min",),
                    min=("data_min",),
                    max=("data_max",),
                    step=0.1,
                    thumb_label=True,
                    dense=True,
                )

                vuetify.VSlider(
                    label="Max Temperature",
                    v_model=("temp_max",),
                    min=("data_min",),
                    max=("data_max",),
                    step=0.1,
                    thumb_label=True,
                    dense=True,
                )

                # Reset button
                vuetify.VBtn(
                    "Reset Range",
                    block=True,
                    outlined=True,
                    small=True,
                    click="temp_min = data_min; temp_max = data_max",
                )

        # Main view
        view = vtk_widgets.VtkRemoteView(render_window, interactive_quality=80, interactive_ratio=1)
        ctrl.view_update = view.update

# Start the server
if __name__ == "__main__":
    # Start server normally
    server.start()


    
