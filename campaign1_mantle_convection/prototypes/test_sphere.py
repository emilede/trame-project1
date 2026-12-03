from vtkmodules.vtkRenderingCore import (
    vtkRenderer,
    vtkRenderWindow,
    vtkRenderWindowInteractor,
    vtkPolyDataMapper,
    vtkActor,
)
from vtkmodules.vtkFiltersSources import vtkSphereSource
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera

# Create sphere
sphere = vtkSphereSource()
sphere.SetRadius(100.0)
sphere.SetThetaResolution(50)
sphere.SetPhiResolution(50)

# Mapper and actor
mapper = vtkPolyDataMapper()
mapper.SetInputConnection(sphere.GetOutputPort())

actor = vtkActor()
actor.SetMapper(mapper)

# Renderer
renderer = vtkRenderer()
renderer.AddActor(actor)
renderer.SetBackground(0.1, 0.1, 0.2)

# Render window - NATIVE, not remote
render_window = vtkRenderWindow()
render_window.AddRenderer(renderer)
# After render_window.AddRenderer(renderer), add:
render_window.SetSize(800, 600)
render_window.SetWindowName("VTK Sphere Test")

interactor = vtkRenderWindowInteractor()
interactor.SetRenderWindow(render_window)
style = vtkInteractorStyleTrackballCamera()
interactor.SetInteractorStyle(style)

# Start - this opens a native window
render_window.Render()
interactor.Start()