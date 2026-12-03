
# Data files are looked up next to this script; switch there so it runs from any directory.
import os as _os
_os.chdir(_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')))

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
from vtkmodules.util.numpy_support import numpy_to_vtk
import netCDF4 as nc
import glob

from trame.app import get_server
from trame.ui.vuetify import SinglePageLayout
from trame.widgets import vtk as vtk_widgets
from trame.widgets import vuetify

# Load first data file
nc_files = sorted(glob.glob("spherical*.nc"))
filename = nc_files[0]
ds = nc.Dataset(filename)
lats = ds.variables['lat'][:]
lons = ds.variables['lon'][:]
radii = ds.variables['r'][:]
data = ds.variables['temperature'][:]
ds.close()

print(f"Loaded {filename}")
print(f"Data shape: {data.shape}")
print(f"Data range: {data.min()} to {data.max()}")

# Create VTK ImageData (Cartesian grid)
image_data = vtkImageData()
image_data.SetDimensions(len(lons), len(radii), len(lats))
image_data.SetSpacing(1, 1, 1)
flat_data = data.transpose(2, 1, 0).flatten()
vtk_array = numpy_to_vtk(flat_data)
vtk_array.SetName("temperature")
image_data.GetPointData().SetScalars(vtk_array)

# Setup renderer
renderer = vtkRenderer()
render_window = vtkRenderWindow()
render_window.AddRenderer(renderer)

render_window_interactor = vtkRenderWindowInteractor()
render_window_interactor.SetRenderWindow(render_window)
render_window_interactor.GetInteractorStyle().SetCurrentStyleToTrackballCamera()

# Volume rendering setup
volume_mapper = vtkOpenGLGPUVolumeRayCastMapper()
volume_mapper.SetInputData(image_data)
volume_mapper.SetSampleDistance(0.5)

volume = vtkVolume()
volume.SetMapper(volume_mapper)

# Color transfer function
color_func = vtkColorTransferFunction()
color_func.AddRGBPoint(data.min(), 0.0, 0.0, 1.0)
color_func.AddRGBPoint((data.min() + data.max()) / 2, 0.0, 1.0, 0.0)
color_func.AddRGBPoint(data.max(), 1.0, 0.0, 0.0)

# Opacity transfer function
opacity_func = vtkPiecewiseFunction()
opacity_func.AddPoint(data.min(), 0.0)
opacity_func.AddPoint((data.min() + data.max()) / 2, 0.1)
opacity_func.AddPoint(data.max(), 0.8)

volume.GetProperty().SetColor(color_func)
volume.GetProperty().SetScalarOpacity(opacity_func)

renderer.AddVolume(volume)
renderer.SetBackground(0.1, 0.1, 0.1)

# Create server AFTER VTK setup
server = get_server(client_type="vue2")
state, ctrl = server.state, server.controller

# UI
with SinglePageLayout(server) as layout:
    layout.title.set_text("Mantle Visualization - Minimal")

    with layout.content:
        view = vtk_widgets.VtkRemoteView(render_window, interactive_quality=80, interactive_ratio=1)
        ctrl.view_update = view.update

# Start server
if __name__ == "__main__":
    server.start()
