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

from trame.app import get_server
from trame.ui.vuetify import SinglePageLayout
from trame.widgets import vtk as vtk_widgets
from trame.widgets import vuetify

nc_files = sorted(glob.glob("spherical*.nc"))

# setup renderer
renderer = vtkRenderer()
render_window = vtkRenderWindow()
render_window.AddRenderer(renderer)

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

    # Update transfer functions
    color_func.RemoveAllPoints()
    opacity_func.RemoveAllPoints()

    # Simple color map (blue to red)
    color_func.AddRGBPoint(data_min, 0.0, 0.0, 1.0)
    color_func.AddRGBPoint((data_min + data_max) / 2, 0.0, 1.0, 0.0)
    color_func.AddRGBPoint(data_max, 1.0, 0.0, 0.0)

    # Opacity ramp
    opacity_func.AddPoint(data_min, 0.0)
    opacity_func.AddPoint((data_min + data_max) / 2, 0.1)
    opacity_func.AddPoint(data_max, 0.8)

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

# Initialize state
state.timestep = 0
state.variable = "temperature"
state.max_timestep = len(nc_files) - 1

# Connect state changes to update function
state.change("timestep", "variable")(update_visualization)

# UI Layout
with SinglePageLayout(server) as layout:
    layout.title.set_text("Mantle Convection Visualization")
    
    with layout.toolbar:
        vuetify.VSpacer()
        vuetify.VSelect(
            label="Variable",
            v_model=("variable", "temperature"),
            items=("variables", variables),
            hide_details=True,
            style="max-width: 300px",
        )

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
        view = vtk_widgets.VtkRemoteView(render_window, interactive_quality=80, interactive_ratio=1)
        ctrl.view_update = view.update

# Start the server
if __name__ == "__main__":
    server.start()


    
