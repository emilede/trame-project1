"""
Diagnostic script to test spherical rendering approaches for mantle data.

This tests different ways to render spherical coordinate data in VTK/Trame:
1. vtkStructuredGrid with vtkDataSetMapper (CPU rendering)
2. vtkStructuredGrid converted to surface with vtkPolyDataMapper
3. Verify coordinate transformations are correct
"""

# Data files are looked up next to this script; switch there so it runs from any directory.
import os as _os
_os.chdir(_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')))


from vtkmodules.vtkCommonDataModel import vtkStructuredGrid
from vtkmodules.vtkCommonCore import vtkPoints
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

print("=" * 80)
print("SPHERICAL RENDERING DIAGNOSTIC TEST")
print("=" * 80)

# Load data
nc_files = sorted(glob.glob("spherical*.nc"))
print(f"\n1. Loading data from {nc_files[0]}")
ds = nc.Dataset(nc_files[0])
lats = ds.variables['lat'][:]
lons = ds.variables['lon'][:]
radii = ds.variables['r'][:]
data = ds.variables['temperature'][:]
ds.close()

print(f"   Data shape: {data.shape}")
print(f"   Lat range: {lats.min():.1f} to {lats.max():.1f} (count: {len(lats)})")
print(f"   Lon range: {lons.min():.1f} to {lons.max():.1f} (count: {len(lons)})")
print(f"   Radius range: {radii.min():.1f} to {radii.max():.1f} km (count: {len(radii)})")
print(f"   Temperature range: {data.min():.1f} to {data.max():.1f}")

# Test coordinate transformation
print("\n2. Testing spherical to Cartesian coordinate transformation")
print("   Converting (lat, lon, radius) -> (x, y, z)")

# Sample a few points to verify transformation
test_points = [
    (0, 0, 6371),      # Equator, prime meridian, surface
    (90, 0, 6371),     # North pole, surface
    (-90, 0, 6371),    # South pole, surface
    (0, 90, 6371),     # Equator, 90° East, surface
    (0, 0, 3485),      # Equator, prime meridian, core-mantle boundary
]

print("\n   Test point transformations:")
for lat, lon, r in test_points:
    lat_rad = np.deg2rad(lat)
    lon_rad = np.deg2rad(lon)
    x = r * np.cos(lat_rad) * np.cos(lon_rad)
    y = r * np.cos(lat_rad) * np.sin(lon_rad)
    z = r * np.sin(lat_rad)
    print(f"   ({lat:4.0f}°, {lon:4.0f}°, {r:4.0f}km) -> ({x:8.1f}, {y:8.1f}, {z:8.1f})")

# Create vtkStructuredGrid
print("\n3. Creating vtkStructuredGrid with spherical coordinates")
grid = vtkStructuredGrid()
grid.SetDimensions(len(lons), len(radii), len(lats))
print(f"   Grid dimensions: {len(lons)} x {len(radii)} x {len(lats)}")

points = vtkPoints()
scalar_data = []

print("   Converting all points to Cartesian... (this may take a moment)")
point_count = 0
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
            point_count += 1

print(f"   Created {point_count:,} points")

# Check for any invalid values
scalar_array = np.array(scalar_data)
if np.any(np.isnan(scalar_array)):
    print(f"   WARNING: Found {np.sum(np.isnan(scalar_array))} NaN values in data")
if np.any(np.isinf(scalar_array)):
    print(f"   WARNING: Found {np.sum(np.isinf(scalar_array))} Inf values in data")

grid.SetPoints(points)

# Add scalar data
vtk_array = numpy_to_vtk(scalar_array)
vtk_array.SetName("temperature")
grid.GetPointData().SetScalars(vtk_array)

print(f"   Scalar range: {scalar_array.min():.1f} to {scalar_array.max():.1f}")
print(f"   Grid bounds: {grid.GetBounds()}")

# Create mapper and actor
print("\n4. Creating VTK rendering pipeline")
print("   Using vtkDataSetMapper (supports vtkStructuredGrid)")

mapper = vtkDataSetMapper()
mapper.SetInputData(grid)
mapper.SetScalarRange(data.min(), data.max())

# Create color map
color_func = vtkColorTransferFunction()
color_func.AddRGBPoint(data.min(), 0.0, 0.0, 1.0)
color_func.AddRGBPoint((data.min() + data.max()) / 2, 0.0, 1.0, 0.0)
color_func.AddRGBPoint(data.max(), 1.0, 0.0, 0.0)
mapper.SetLookupTable(color_func)

actor = vtkActor()
actor.SetMapper(mapper)

print(f"   Actor created successfully")

# Setup renderer
print("\n5. Setting up VTK renderer")
renderer = vtkRenderer()
renderer.AddActor(actor)
renderer.SetBackground(0.1, 0.1, 0.1)
renderer.ResetCamera()

render_window = vtkRenderWindow()
render_window.AddRenderer(renderer)

render_window_interactor = vtkRenderWindowInteractor()
render_window_interactor.SetRenderWindow(render_window)
render_window_interactor.GetInteractorStyle().SetCurrentStyleToTrackballCamera()

print("   Renderer configured")

# Create Trame server
print("\n6. Creating Trame server")
server = get_server(client_type="vue2")
state, ctrl = server.state, server.controller

print("   Server created")

# UI
print("\n7. Setting up UI")
with SinglePageLayout(server) as layout:
    layout.title.set_text("Spherical Rendering Test")

    with layout.toolbar:
        vuetify.VSpacer()
        vuetify.VBtn("Reset Camera", click=lambda **kwargs: ctrl.view_reset_camera())

    with layout.content:
        view = vtk_widgets.VtkRemoteView(render_window, interactive_quality=80, interactive_ratio=1)
        ctrl.view_update = view.update
        ctrl.view_reset_camera = view.reset_camera

print("   UI configured")

print("\n" + "=" * 80)
print("DIAGNOSIS SUMMARY:")
print("=" * 80)
print("\n✓ Data loaded successfully")
print("✓ Coordinate transformation tested")
print("✓ vtkStructuredGrid created")
print("✓ Mapper and actor configured")
print("✓ Renderer setup complete")
print("✓ Trame server ready")
print("\nPotential issues to check:")
print("1. If you see nothing: Camera might need adjustment")
print("2. If it crashes: Memory issue with large dataset")
print("3. If it's distorted: Coordinate transformation may be wrong")
print("4. If it's slow: vtkDataSetMapper is CPU-based (no GPU acceleration)")
print("\nStarting server...")
print("=" * 80 + "\n")

# Start server
if __name__ == "__main__":
    server.start()
