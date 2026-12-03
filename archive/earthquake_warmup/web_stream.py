
# Data files are looked up next to this script; switch there so it runs from any directory.
import os as _os
_os.chdir(_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)))))

import pandas as pd
import time
import asyncio
from vtkmodules.vtkCommonCore import vtkPoints
from vtk import (
    vtkFloatArray,
    vtkVertexGlyphFilter,
    vtkPolyData,
    vtkPolyDataMapper,
    vtkActor,
    vtkRenderer,
    vtkRenderWindow,
    vtkRenderWindowInteractor,
    vtkScalarBarActor,
    vtkLookupTable,
)
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleSwitch #noqa
import vtkmodules.vtkRenderingOpenGL2 #noqa

from trame.app import get_server
from trame.ui.vuetify import SinglePageLayout
from trame.widgets import vtk as vtk_widgets
from trame.widgets import vuetify

DEBUG = False

if DEBUG:
    coast_actor = None  # Skip coastlines entirely
    r = 1000
else:
    from coastlines import coast_actor
    r = None


# Setup buttons, get coastlines, overtime ui 
# SETUP EQ DATA IN VTK --------------------------------------------------------

eq_points = vtkPoints() # this is just a list of points in 3D space
df = pd.read_csv('eq_data.csv', nrows=1000)
df['time'] = pd.to_datetime(df['time'])
df = df[df['mag'] > 0]  # remove invalid magnitudes
df = df.sort_values('time')

# Calculate days since start
start_time = df['time'].min()
df['days_since_start'] = (df['time'] - start_time).dt.total_seconds() / 86400
print(df[['time', 'days_since_start']].head())

def create_earthquake_actor(filtered_df):
    eq_points = vtkPoints()
    mag_array = vtkFloatArray()
    depth_scale = 0.01
    
    for index, row in filtered_df.iterrows():
        eq_points.InsertNextPoint(
            row['longitude'],
            row['latitude'],
            row['depth'] * depth_scale
        )
        mag_array.InsertNextValue(row['mag'])
    
    mag_array.SetName('Magnitude')
    
    eq_poly = vtkPolyData()
    eq_poly.SetPoints(eq_points)
    eq_poly.GetPointData().AddArray(mag_array)
    eq_poly.GetPointData().SetActiveScalars('Magnitude')
    
    eq_vertex = vtkVertexGlyphFilter()
    eq_vertex.SetInputData(eq_poly)
    eq_vertex.Update()
    
    eq_mapper = vtkPolyDataMapper()
    eq_mapper.SetInputConnection(eq_vertex.GetOutputPort())
    eq_mapper.SetScalarRange(mag_array.GetRange())
    eq_mapper.ScalarVisibilityOn()
    eq_mapper.SelectColorArray('Magnitude')

    lut = vtkLookupTable()
    lut.SetNumberOfTableValues(256)  # Smooth gradient with 256 colors
    lut.SetHueRange(0.667, 0.0)  # Blue to red
    lut.SetRange(mag_array.GetRange())  # set actual magnitude range
    lut.Build()
    eq_mapper.SetLookupTable(lut)
    
    eq_actor = vtkActor()
    eq_actor.SetMapper(eq_mapper)
    eq_actor.GetProperty().SetPointSize(3)
    
    return eq_actor

renderer = vtkRenderer()

# Later when adding to renderer
if coast_actor:
    renderer.AddActor(coast_actor)
    coast_actor.GetProperty().SetColor(1, 1, 1)  # White lines
    coast_actor.GetProperty().SetLineWidth(1)

renderer.ResetCamera() 
#eq_renderer.SetBackground()

renderWindow = vtkRenderWindow()
renderWindow.AddRenderer(renderer)

renderWindowInteractor = vtkRenderWindowInteractor()
renderWindowInteractor.SetRenderWindow(renderWindow)
renderWindowInteractor.GetInteractorStyle().SetCurrentStyleToTrackballCamera()

# Track all renders for FPS calculation
def on_any_render(_obj, _event):
    global render_count, last_fps_update
    render_count += 1

    current_time = time.time()
    elapsed = current_time - last_fps_update

    # Update FPS every 0.5 seconds
    if elapsed >= 0.5:
        fps = render_count / elapsed
        state.fps = round(fps, 2)
        render_count = 0
        last_fps_update = current_time

def check_idle():
    """Check if we've gone idle (no renders) and reset FPS to 0"""
    current_time = time.time()
    if current_time - last_fps_update > 1.0:  # No renders for 1 second
        if state.fps != 0:
            state.fps = 0.0

renderWindow.AddObserver('EndEvent', on_any_render)

# -----------------------------------------------------------------------------
# Get a server to work with
# -----------------------------------------------------------------------------

server = get_server(client_type = "vue2")
state, ctrl = server.state, server.controller

# Initialize time slider state
max_days = df['days_since_start'].max()
state.time_days = max_days  # Start showing all earthquakes

# FPS tracking
state.fps = 0.0
render_count = 0
last_fps_update = time.time()

# After creating initial actor
eq_actor = create_earthquake_actor(df)
current_eq_actor = eq_actor  # Store in module variable, not state

# Create scalar bar
scalar_bar = vtkScalarBarActor()
scalar_bar.SetLookupTable(current_eq_actor.GetMapper().GetLookupTable())
scalar_bar.SetTitle("Magnitude")
scalar_bar.SetNumberOfLabels(5)
scalar_bar.SetWidth(0.1)  # 10% of window width
scalar_bar.SetHeight(0.8)  # 80% of window height
scalar_bar.SetPosition(0.88, 0.1)  # Position on right side
renderer.AddActor2D(scalar_bar)

def update_earthquakes(time_days, **kwargs):
    global current_eq_actor

    # Filter earthquakes up to selected time
    filtered_df = df[df['days_since_start'] <= time_days]

    # Remove old actor
    renderer.RemoveActor(current_eq_actor)

    # Create new actor with filtered data
    current_eq_actor = create_earthquake_actor(filtered_df)

    # Add to renderer
    renderer.AddActor(current_eq_actor)
    ctrl.view_update()
    
# Connect state change to update
state.change("time_days")(update_earthquakes)

# -----------------------------------------------------------------------------
# GUI
# -----------------------------------------------------------------------------

def reset_camera(**kwargs):
    camera = renderer.GetActiveCamera()
    camera.SetFocalPoint(0, 0, 0)
    camera.SetPosition(0, 0, 400)
    camera.SetViewUp(0, 1, 0)
    ctrl.view_reset_camera()

with SinglePageLayout(server) as layout:
    layout.title.set_text("Earthquake visualization")

    with layout.content:
        view = vtk_widgets.VtkRemoteView(renderWindow, interactive_quality=80, interactive_ratio=1)
        ctrl.view_update = view.update
        ctrl.view_reset_camera = view.reset_camera
    
    with layout.toolbar:
        vuetify.VSpacer()
        vuetify.VBtn("Reset View", click=reset_camera)
        vuetify.VSlider(
            v_model=("time_days", max_days),
            min=0,
            max=max_days,
            step=0.1,
            label="Days Since Start",
            style="max-width: 400px; margin-left: 20px; padding-top: 20px;",
        )
        vuetify.VChip(
            "FPS: {{ fps }}",
            color="primary",
            style="margin-left: 20px;",
        )

# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------

async def fps_monitor():
    """Background task to reset FPS when idle"""
    while True:
        await asyncio.sleep(0.5)
        check_idle()

if __name__ == "__main__":
    # Start FPS monitoring task
    server.controller.on_server_ready.add(lambda **kwargs: asyncio.create_task(fps_monitor()))
    server.start()















