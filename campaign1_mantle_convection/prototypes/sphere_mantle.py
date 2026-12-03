
# Data files are looked up next to this script; switch there so it runs from any directory.
import os as _os
_os.chdir(_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')))

from trame.app import get_server
from trame.ui.vuetify3 import SinglePageLayout
from trame.widgets import vuetify3, vtk as vtk_widgets
from vtkmodules.vtkCommonDataModel import vtkImageData, vtkPolyData
from vtkmodules.vtkRenderingCore import (
    vtkRenderer,
    vtkRenderWindow,
    vtkRenderWindowInteractor,
    vtkColorTransferFunction,
    vtkPolyDataMapper,
    vtkActor,
)
from vtkmodules.vtkCommonCore import vtkPoints, vtkFloatArray
from vtkmodules.vtkCommonDataModel import vtkCellArray
from vtkmodules.util.numpy_support import numpy_to_vtk
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera
from vtkmodules.vtkRenderingCore import vtkRenderWindowInteractor
import netCDF4 as nc
import numpy as np
import glob

# Create server
server = get_server()
state, ctrl = server.state, server.controller

nc_files = sorted(glob.glob("spherical*.nc"))
state.timestep = 0
state.variable = "temperature"
state.max_timestep = len(nc_files) - 1

# Setup renderer
renderer = vtkRenderer()
render_window = vtkRenderWindow()
render_window.AddRenderer(renderer)
render_window.SetOffScreenRendering(0)
render_window_interactor = vtkRenderWindowInteractor()
render_window_interactor.SetRenderWindow(render_window)
style = vtkInteractorStyleTrackballCamera()
render_window_interactor.SetInteractorStyle(style)

# Sphere surface mapper
mapper = vtkPolyDataMapper()
actor = vtkActor()
actor.SetMapper(mapper)
renderer.AddActor(actor)

color_func = vtkColorTransferFunction()
renderer.SetBackground(0.1, 0.1, 0.1)

def read_data(timestep, variable):
    filename = nc_files[timestep]
    ds = nc.Dataset(filename)
    
    lats = ds.variables['lat'][:]
    lons = ds.variables['lon'][:]
    radii = ds.variables['r'][:]
    data = ds.variables[variable][:]
    
    ds.close()
    return data, lats, lons, radii

def create_sphere_surface(data, lats, lons, radii, depth_index=-1):
    """
    Create a sphere showing data at a specific depth
    depth_index: which radius layer to show (-1 = surface)
    """
    # Get data at this depth
    surface_data = data[:, depth_index, :]  # Shape: (180, 360)
    r = radii[depth_index]
    
    print(f"Creating sphere at radius {r:.1f} km")
    
    # Create points
    points = vtkPoints()
    scalars = vtkFloatArray()
    scalars.SetName("temperature")
    
    # Build triangulated sphere
    point_ids = []
    for i, lat in enumerate(lats):
        row = []
        for j, lon in enumerate(lons):
            lat_rad = np.deg2rad(lat)
            lon_rad = np.deg2rad(lon)
            
            x = r * np.cos(lat_rad) * np.cos(lon_rad)
            y = r * np.cos(lat_rad) * np.sin(lon_rad)
            z = r * np.sin(lat_rad)
            
            pid = points.InsertNextPoint(x, y, z)
            scalars.InsertNextValue(surface_data[i, j])
            row.append(pid)
        point_ids.append(row)
    
    # Create triangles
    triangles = vtkCellArray()
    for i in range(len(lats)-1):
        for j in range(len(lons)-1):
            # Two triangles per quad
            triangles.InsertNextCell(3)
            triangles.InsertCellPoint(point_ids[i][j])
            triangles.InsertCellPoint(point_ids[i+1][j])
            triangles.InsertCellPoint(point_ids[i+1][j+1])
            
            triangles.InsertNextCell(3)
            triangles.InsertCellPoint(point_ids[i][j])
            triangles.InsertCellPoint(point_ids[i+1][j+1])
            triangles.InsertCellPoint(point_ids[i][j+1])
    
    # Create polydata
    polydata = vtkPolyData()
    polydata.SetPoints(points)
    polydata.SetPolys(triangles)
    polydata.GetPointData().SetScalars(scalars)
    
    return polydata

@state.change("timestep", "variable")
def update_visualization(timestep, variable, **kwargs):
    # Load data
    data, lats, lons, radii = read_data(timestep, variable)
    
    # Create sphere surface (outer surface by default)
    vtk_data = create_sphere_surface(data, lats, lons, radii, depth_index=-1)
    
    # Update mapper
    mapper.SetInputData(vtk_data)
    
    # Update colors
    data_min, data_max = data.min(), data.max()
    mapper.SetScalarRange(data_min, data_max)
    
    color_func.RemoveAllPoints()
    color_func.AddRGBPoint(data_min, 0.0, 0.0, 1.0)
    color_func.AddRGBPoint((data_min + data_max) / 2, 0.0, 1.0, 0.0)
    color_func.AddRGBPoint(data_max, 1.0, 0.0, 0.0)
    
    mapper.SetLookupTable(color_func)
    
    ctrl.view_update()

# UI
variables = [
    "temperature",
    "temperature anomaly",
    "thermal conductivity",
    "thermal expansivity",
    "spin transition-induced density anomaly",
]

with SinglePageLayout(server) as layout:
    layout.title.set_text("Mantle Convection - Sphere Surface")
    
    with layout.toolbar:
        vuetify3.VSpacer()
        vuetify3.VSelect(
            label="Variable",
            v_model=("variable", "temperature"),
            items=("variables", variables),
            hide_details=True,
            density="compact",
            style="max-width: 300px",
        )
        
        vuetify3.VSlider(
            label="Timestep",
            v_model=("timestep", 0),
            min=0,
            max=("max_timestep",),
            step=1,
            hide_details=True,
            density="compact",
            style="max-width: 400px",
        )
    
    with layout.content:
        with vuetify3.VContainer(fluid=True, classes="pa-0 fill-height"):
            view = vtk_widgets.VtkRemoteView(render_window)
            ctrl.view_update = view.update

update_visualization(0, "temperature")

if __name__ == "__main__":
    server.start()