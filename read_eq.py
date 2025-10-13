import pandas as pd
from vtkmodules.vtkCommonCore import vtkPoints
from vtk import vtkFloatArray, vtkVertexGlyphFilter, vtkPolyData, vtkPolyDataMapper, vtkActor, vtkRenderer, vtkRenderWindow, vtkRenderWindowInteractor
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleSwitch #noqa
import vtkmodules.vtkRenderingOpenGL2 #noqa

from trame.app import get_server
from trame.ui.vuetify import SinglePageLayout
from trame.widgets import vtk as vtk_widgets

# Setup buttons, get coastlines, overtime ui 
# SETUP EQ DATA IN VTK --------------------------------------------------------

eq_points = vtkPoints() # this is just a list of points in 3D space
df = pd.read_csv('eq_data.csv')

mag_array = vtkFloatArray()

for index, row in df.iterrows(): #this function adds the points from the csv to the vtk data structure
    eq_points.InsertNextPoint(
            row['longitude'],
            row['latitude'],
            row['depth']
    )
    mag_array.InsertNextValue(row['mag'])

mag_array.SetName('Magnitude')

eq_poly = vtkPolyData() # this is a container holding points and data attributes, like magnitude for these points
eq_poly.SetPoints(eq_points)
eq_poly.GetPointData().AddArray(mag_array) # adds the magnitude array to our vtkPolyData structure 
eq_poly.GetPointData().SetActiveScalars('Magnitude')

eq_vertex = vtkVertexGlyphFilter() # this converts my raw points and the corresponding information into actual renderable vertices

eq_vertex.SetInputData(eq_poly) 
eq_vertex.Update()

eq_mapper = vtkPolyDataMapper() 
eq_mapper.SetInputConnection(eq_vertex.GetOutputPort())
eq_mapper.SetScalarRange(mag_array.GetRange())
eq_mapper.ScalarVisibilityOn()
eq_mapper.SelectColorArray('Magnitude')

eq_actor = vtkActor()
eq_actor.SetMapper(eq_mapper)

eq_renderer = vtkRenderer()
eq_renderer.AddActor(eq_actor)
eq_renderer.ResetCamera() 
#eq_renderer.SetBackground()

renderWindow = vtkRenderWindow()
renderWindow.AddRenderer(eq_renderer)

renderWindowInteractor = vtkRenderWindowInteractor()
renderWindowInteractor.SetRenderWindow(renderWindow)
renderWindowInteractor.GetInteractorStyle().SetCurrentStyleToTrackballCamera()

# -----------------------------------------------------------------------------
# Get a server to work with
# -----------------------------------------------------------------------------

server = get_server(client_type = "vue2")

# -----------------------------------------------------------------------------
# GUI
# -----------------------------------------------------------------------------

with SinglePageLayout(server) as layout:
    layout.title.set_text("Hello trame")
    
    with layout.content:
        vtk_widgets.VtkRemoteView(renderWindow)

# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------

if __name__ == "__main__":
    server.start()















