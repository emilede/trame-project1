
# Data files are looked up next to this script; switch there so it runs from any directory.
import os as _os
_os.chdir(_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)))))

import pandas as pd
import time
from collections import deque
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
    vtkTextActor,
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

eq_actor = create_earthquake_actor(df)
renderer.AddActor(eq_actor)

renderer.ResetCamera()
#eq_renderer.SetBackground()

# FPS tracking setup
frame_times = deque(maxlen=30)
last_frame_time = time.time()

# Create FPS text actor
fps_text = vtkTextActor()
fps_text.SetInput("FPS: 0.0")
fps_text.GetTextProperty().SetFontSize(24)
fps_text.GetTextProperty().SetColor(1.0, 1.0, 1.0)
fps_text.SetPosition(10, 10)
renderer.AddActor2D(fps_text)

renderWindow = vtkRenderWindow()
renderWindow.AddRenderer(renderer)

renderWindowInteractor = vtkRenderWindowInteractor()
renderWindowInteractor.SetRenderWindow(renderWindow)
renderWindowInteractor.GetInteractorStyle().SetCurrentStyleToTrackballCamera()

# FPS callback function - called after each render
def update_fps(_obj, _event):
    global last_frame_time

    current_time = time.time()
    frame_time = current_time - last_frame_time
    frame_times.append(frame_time)
    last_frame_time = current_time

    # Calculate average FPS
    if len(frame_times) > 0:
        avg_frame_time = sum(frame_times) / len(frame_times)
        fps = round(1.0 / avg_frame_time, 2) if avg_frame_time > 0 else 0.0
        fps_text.SetInput(f"FPS: {fps}")

# Add observer to track actual renders
renderWindow.AddObserver('EndEvent', update_fps)

# Show the window
renderWindow.Render()
renderWindowInteractor.Initialize()
renderWindowInteractor.Start() 















