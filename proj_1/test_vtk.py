import vtk

# Create a simple sphere
sphere = vtk.vtkSphereSource()
sphere.SetRadius(1.0)

# Mapper
mapper = vtk.vtkPolyDataMapper()
mapper.SetInputConnection(sphere.GetOutputPort())

# Actor
actor = vtk.vtkActor()
actor.SetMapper(mapper)

# Renderer
renderer = vtk.vtkRenderer()
renderer.AddActor(actor)
renderer.SetBackground(0.1, 0.2, 0.4)

# Render Window
render_window = vtk.vtkRenderWindow()
render_window.SetSize(800, 600)
render_window.SetWindowName("VTK Test - M3 Mac")
render_window.AddRenderer(renderer)

# Interactor
interactor = vtk.vtkRenderWindowInteractor()
interactor.SetRenderWindow(render_window)

print("About to render...")
render_window.Render()
print("Render called, starting interactor...")
interactor.Start()
print("Interactor finished")