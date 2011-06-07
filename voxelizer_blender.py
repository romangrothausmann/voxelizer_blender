#!BPY
"""
Name: 'Voxelizer'
Blender: 242
Group: 'Object'
Tooltip: 'Voxelizes selected meshes'
"""
__author__ = ["Roman Grothausmann"]
__url__ = ("blender", "blenderartists", "http://yorik.orgfree.com")
__version__ = "0"
__bpydoc__ = """\
The script voxelizes slected meshes into a voxel representation saved to a MetaFile (*.mhd). The image resolution is chosen one-to-one to blender units and is scaled by the specified factor. Even not closed meshes can be voxelized, possibly with artefacts.
"""
# -*- coding: iso-8859-15 -*-

###Blender script to voxelize all mesh-objects
##image resolution is chosen one-to-one to blender units
##01: modified to write TIFs
##02: added blender GUI


#import sys
#import time

import sys,os
import pdb
import bpy
import Blender
from Blender.BGL import *
from Blender.Draw import *

sys.path.append(os.path.expanduser('~')+"/localusr/lib64/") #vtk-python path
import vtk

import VTKBlender

sys.path.append(os.path.expanduser('~')+"/localusr/lib64/")

# Polygon Parameters
T_Scale        = Create(1.0)

# Events
EVENT_NOEVENT = 1
EVENT_DRAW    = 2
EVENT_EXIT    = 3


######################################################
# Zeichnen der GUI
######################################################
def draw():
    global T_Scale
    global EVENT_NOEVENT, EVENT_DRAW, EVENT_EXIT

    ########## Titel
    glClear(GL_COLOR_BUFFER_BIT)
    glRasterPos2d(8, 103)
    Text('Blender VTK voxelizer')

    ######### Die Parameter der GUI Buttons
    glRasterPos2d(8, 83)
    Text("Parameter:")
    T_Scale = Number('Scale: ', EVENT_NOEVENT, 10, 55, 210, 18,
                    T_Scale.val, 0.001, 1000, 'Scale value');

    ######### Zeichnen- und Exitbuttons
    Button('Voxelize',EVENT_DRAW , 10, 10, 80, 18)
    Button('Exit',EVENT_EXIT , 140, 10, 80, 18)

def event(evt, val):       
    if (evt == QKEY and not val):
            Exit()

def bevent(evt):
    global T_Scale
    global EVENT_NOEVENT, EVENT_DRAW, EVENT_EXIT

    ######### GUI Events behandeln
    if (evt == EVENT_EXIT):
            Exit()
    elif (evt== EVENT_DRAW):
            voxelize(T_Scale.val)
            #Blender.Redraw()

Register(draw, event, bevent)


def voxelize(scale):

    print "retrieve mesh data from blender."
    appendFilter = vtk.vtkAppendPolyData()

    #selection = Blender.Object.GetSelected()
    scn = bpy.data.scenes.active
    mesh_obs = [ob for ob in scn.objects.selected if ob.type == 'Mesh']
    #scn.objects.selected = [] # select none
    print "-> scene contains %d mesh objects."%len(mesh_obs)
    cnt = 0
    for ob in mesh_obs:
        cnt += 1
        #print ob.getSize()
        #ob.setSize(100.0,100.0,100.0)
        #print ob.getSize()
        o_bmesh = ob.getData(mesh=1)
        bmesh= o_bmesh.__copy__() #that's the one!!!
        #mesh.recalcNormals(0) #normals outwards
        bmesh.transform(ob.matrix, recalc_normals=True) # transform local coordinates to world coordinates.
        appendFilter.AddInput(VTKBlender.BlenderToPolyData(bmesh))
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

    #scale=2.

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

    filename = "voxelModel.mhd"
    #filename = "voxelModel.tif"
    print "write voxel data to '" + filename + "'",
    aWriter = vtk.vtkMetaImageWriter()
    #aWriter = vtk.vtkTIFFWriter()
    aWriter.SetInputConnection(stencil.GetOutputPort())
    #aWriter.SetInputConnection(shiftScale.GetOutputPort())
    aWriter.SetFileName(filename)
    aWriter.SetFileDimensionality(3)
    aWriter.SetCompression(False)#for mhd
    #aWriter.SetCompressionToPackBits()#for tif

    aWriter.Write()
    print " done."
