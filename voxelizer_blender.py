###Blender script to voxelize all mesh-objects
##image resolution is chosen one-to-one to blender units
##01: modified to write TIFs


#import sys
#import time

import sys
import pdb
import bpy
import vtk
import VTKBlender


print "retrieve mesh data from blender."
appendFilter = vtk.vtkAppendPolyData()

scn = bpy.data.scenes.active
scn.objects.selected = [] # select none
mesh_obs = [ob for ob in scn.objects if ob.type == 'Mesh']
print "-> scene contains %d mesh objects."%len(mesh_obs)
cnt = 0
for ob in mesh_obs:
    cnt += 1
    #print ob.getSize()
    #ob.setSize(100.0,100.0,100.0)
    #print ob.getSize()
    mesh = ob.getData(mesh=1)
    mesh.transform(ob.matrix, recalc_normals=True) # transform local coordinates
                                                   # to world coordinates.
    appendFilter.AddInput(VTKBlender.BlenderToPolyData(mesh))
print "-> retrieved %i mesh objects"%cnt

appendFilter.Update()
mesh = appendFilter.GetOutput()
print "Mesh bounds are %s"%str(mesh.GetBounds())

#print "create sphere."
#sg = vtk.vtkSphereSource()
#sg.SetRadius(30)
#sg.SetCenter(30, 30, 30)
#sg.SetPhiResolution(24)
#sg.SetThetaResolution(24)
#sg.Update()

#pdb.pm()

#print "triangle filter."
triangle = vtk.vtkTriangleFilter()
triangle.SetInput(appendFilter.GetOutput())
#triangle.SetInput(sg.GetOutput())
triangle.Update()
#print "sptripper."
stripper = vtk.vtkStripper()
stripper.SetInput(triangle.GetOutput())
stripper.Update()
#print "PolyDataToImageStencil."

scale=2.

#(minX, maxX, minY, maxY, minZ, maxZ) = map(int, mesh.GetBounds())#convert tuple of floats to ints ;-)
#(minX, maxX, minY, maxY, minZ, maxZ) = map(int, [x*scale for x in mesh.GetBounds()])#convert tuple of floats to ints ;-)
(minX, maxX, minY, maxY, minZ, maxZ) = [int(x*scale) for x in mesh.GetBounds()]#convert tuple of floats to ints ;-)
#print (minX, maxX, minY, maxY, minZ, maxZ)
(minX, maxX, minY, maxY, minZ, maxZ) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)#pad image with 1 voxel on each side
print (minX, maxX, minY, maxY, minZ, maxZ)
print maxX-minX, maxY-minY, maxZ-minZ

ps1= 1./scale #pixel size, make sure it's a float division!!!!
#ps2= 1./scale #pixel size
#ps1= 1 #pixel size
ps2= 1 #pixel size

polyToStencilFilter = vtk.vtkPolyDataToImageStencil()
polyToStencilFilter.SetInput(stripper.GetOutput())
polyToStencilFilter.SetOutputWholeExtent(minX, maxX, minY, maxY, minZ, maxZ)
polyToStencilFilter.SetOutputSpacing(ps1, ps1, ps1)
#polyToStencilFilter.SetOutputSpacing(0.5, 0.5, 0.5)
polyToStencilFilter.SetOutputOrigin(0.0, 0.0, 0.0)
#polyToStencilFilter.SetInput(appendFilter.GetOutput())
polyToStencilFilter.Update()
#print "vtkImageData."
image = vtk.vtkImageData();
image.SetSpacing(ps2, ps2, ps2);#does this spacing matter???
image.SetOrigin(0.0, 0.0, 0.0);
image.SetExtent(minX, maxX, minY, maxY, minZ, maxZ);
image.SetScalarTypeToUnsignedChar();
#image.SetScalarTypeToFloat();
image.AllocateScalars();
#print "vtkImageStencil."
stencil = vtk.vtkImageStencil()
stencil.SetInput(image)
stencil.SetStencil(polyToStencilFilter.GetOutput())
stencil.ReverseStencilOn()
stencil.SetBackgroundValue(255.0)
stencil.Update()
#print "vtkImageViewer."
#viewer = vtk.vtkImageViewer()
#viewer.SetInputConnection(stencil.GetOutputPort())
#viewer.SetZSlice(0)
#viewer.SetColorWindow(2000)
#viewer.SetColorLevel(1000)
#viewer.Render()

# shiftScale = vtk.vtkImageShiftScale()
# shiftScale.SetShift(0.0)
# shiftScale.SetScale(255.0)
# shiftScale.SetOutputScalarTypeToUnsignedChar()
# shiftScale.SetInputConnection(stencil.GetOutputPort())

#filename = "voxelModel.mhd"
filename = "voxelModel.tif"
print "write voxel data to '" + filename + "'"
#aWriter = vtk.vtkMetaImageWriter()
aWriter = vtk.vtkTIFFWriter()
aWriter.SetInputConnection(stencil.GetOutputPort())
#aWriter.SetInputConnection(shiftScale.GetOutputPort())
aWriter.SetFileName(filename)
aWriter.SetFileDimensionality(3)
#aWriter.SetCompression(False)#for mhd
aWriter.SetCompressionToPackBits()#for tif

aWriter.Write()
