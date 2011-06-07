#!BPY
"""
Name: 'Voxelizer'
Blender: 242
Group: 'Object'
Tooltip: 'Voxelizes selected meshes'
"""
__author__ = ["Roman Grothausmann"]
__version__ = "0"
__bpydoc__ = """\
The script voxelizes slected meshes into a voxel representation saved to a MetaFile (*.mhd). The image resolution is chosen one-to-one to blender units and is scaled by the specified factor. Even not closed meshes can be voxelized, possibly with artefacts.
"""
# -*- coding: iso-8859-15 -*-

###Blender script to voxelize all mesh-objects
##image resolution is chosen one-to-one to blender units
##01: modified to write TIFs
##02: added blender GUI
##03: better blender GUI and surface-check
##04: added progress report ;-) http://www.blender.org/documentation/249PythonDoc/Window-module.html
###progressEvent and EndEvent grouped (wicked!!!!) to allow nice progress output on console as well ;-)))
##05: trying to catch write error

#import sys
#import time

import sys,os
#import pdb
import bpy
#import Blender
#from Blender.BGL import *
#from Blender.Draw import *
from Blender import Draw, Scene, Window

sys.path.append(os.path.expanduser('~')+"/localusr/lib64/") #vtk-python path

try:
    import vtk
except ImportError, error:
    sys.stderr.write("Error: %s.\n"%error)
    sys.stderr.write("Please check if the vtk library for Python is correctly installed.\n")
    sys.exit(1)

try:
    import VTKBlender
except ImportError, error:
    sys.stderr.write("Error: %s.\n"%error)
    sys.stderr.write("Please check if the VTKBlender library for Python is correctly installed.\n")
    sys.exit(1)



##### globals and defaults #####################################################

invocation_name     = os.path.basename(sys.argv[0])

(QUIET, VERB)       = (0, 1)
verbosity           = VERB
check_surface       = True

progress_info_str= ""

##### function definitions #####################################################


class ErrorObserver: #http://www.cognitive-antics.net/mw/index.php?title=VTK/Python_ErrorObserver

   def __init__(self):
       self.__ErrorOccurred = False
       self.__ErrorMessage = None
       self.CallDataType = 'string0'

   def __call__(self, obj, event, message):
       self.__ErrorOccurred = True
       self.__ErrorMessage = message

   def ErrorOccurred(self):
       occ = self.__ErrorOccurred
       self.__ErrorOccurred = False
       return occ

   def ErrorMessage(self):
       return self.__ErrorMessage


def print_info(level, message_str):
    global verbosity
    if level <= verbosity: sys.stdout.write(message_str); sys.stdout.flush()

def print_vtk_progress(obj, event):
    global progress_info_str

    prog= obj.GetProgress()
    print_info(VERB, "\rProgress of %s: %5.1f%%"%(progress_info_str, 100.0*prog))
    #print_info(VERB, " %5.1f%%\b\b\b\b\b\b\b"%(100.0*prog))
    #Window.DrawProgressBar(prog, " %5.1f%%\b\b\b\b\b\b\b"%(100.0*prog))
    Window.DrawProgressBar(prog, progress_info_str)

def print_vtk_end(obj, event):
    #global progress_info_str
    print_info(VERB, " done.\n")


def m_AddObserver(filter): #(ProcessObject* o)
    filter.AddObserver("ProgressEvent", print_vtk_progress)
    filter.AddObserver("EndEvent", print_vtk_end)

def get_num_open_edges(sampleMesh, print_vtk_progress=None):
    global progress_info_str

    """Check mesh surface for open edges."""
    featureEdges = vtk.vtkFeatureEdges()
    featureEdges.FeatureEdgesOff()
    featureEdges.BoundaryEdgesOn()
    featureEdges.NonManifoldEdgesOn()
    featureEdges.SetInput(sampleMesh)
    if print_vtk_progress:
        progress_info_str= "Surface check (1 of 4)"
        #featureEdges.AddObserver("ProgressEvent", print_vtk_progress)
        m_AddObserver(featureEdges)
    featureEdges.Update()
    num_open_edges = featureEdges.GetOutput().GetNumberOfCells()
    return num_open_edges

# def check_surface(particleMesh, sampleMesh, print_vtk_progress=None):
#     """Check mesh surface if closed."""
#     selectEnclosedPoints = vtk.vtkSelectEnclosedPoints()
#     selectEnclosedPoints.SetInput(particleMesh)
#     selectEnclosedPoints.SetSurface(sampleMesh)
#     selectEnclosedPoints.SetTolerance(0.0)
#     selectEnclosedPoints.CheckSurfaceOn()#needed with get_num_open_edges ??? #only checks when Update() is run???
#     if print_vtk_progress:
#         selectEnclosedPoints.AddObserver("ProgressEvent", print_vtk_progress)
#     selectEnclosedPoints.Update()
#     return selectEnclosedPoints.GetOutput()


def voxelize(sel, scale, filename, check_surface):
    global progress_info_str

    print "retrieve mesh data from blender."
    appendFilter = vtk.vtkAppendPolyData()
    pd = vtk.vtkPolyData() 

    #selection = Blender.Object.GetSelected()
    scn = bpy.data.scenes.active
    #scn= sel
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
        pd= VTKBlender.BlenderToPolyData(bmesh)
        if check_surface:
            print_info(VERB, "* Check whether sample mesh is a closed surface.\n")
            num_open_edges = get_num_open_edges(pd, print_vtk_progress)
            if num_open_edges:
                print_info(VERB, "Found %d open edges. Voxelization might suffer from artefacts!\n"%num_open_edges)
            else:
                print_info(VERB, "Found no open edges.\n")
        appendFilter.AddInput(pd)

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
    if print_vtk_progress:
        progress_info_str= "vtkPolyDataToImageStencil (2 of 4)"
        #polyToStencilFilter.AddObserver("ProgressEvent", print_vtk_progress)
        m_AddObserver(polyToStencilFilter)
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
    if print_vtk_progress:
        progress_info_str= "vtkImageStencil (3 of 4)"
        #stencil.AddObserver("ProgressEvent", print_vtk_progress)
        m_AddObserver(stencil)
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
    #filename = "voxelModel.tif"
    #print "write voxel data to '" + filename + "'",
    aWriter = vtk.vtkMetaImageWriter()
    #aWriter = vtk.vtkTIFFWriter()
    aWriter.SetInputConnection(stencil.GetOutputPort())
    #aWriter.SetInputConnection(shiftScale.GetOutputPort())
    aWriter.SetFileName(filename)
    aWriter.SetFileDimensionality(3)
    aWriter.SetCompression(False)#for mhd
    #aWriter.SetCompressionToPackBits()#for tif

    if print_vtk_progress:
        progress_info_str= "vtkMetaImageWriter (4 of 4)"
        #stencil.AddObserver("ProgressEvent", print_vtk_progress)
        m_AddObserver(aWriter)

    e = ErrorObserver()
    aWriter.AddObserver('ErrorEvent', e)

    aWriter.Write()
    if e.ErrorOccurred():
        print e.ErrorMessage()
    # try:
    #     aWriter.Write()
    # except:
    #     print "ExceptionObject caught! "#,   error
    #     #sys.exit(-1)
    #     return -1;

    finish()
    #print " done."



def main(): #http://www.blender.org/documentation/249PythonDoc/Draw-module.html
    scn = Scene.GetCurrent()
    if not scn.objects.context:
        return


    T_FName= Draw.Create("voxelizer_out.mhd")#Create a default Button object.
    T_Scale= Draw.Create(1.0)#Create a default Button object.
    T_Check= Draw.Create(1)#Create a default Button object.

    pup_block = [\
    ('Name:',  T_FName, 0, 399, 'File name to save the voxel data in' ),\
    ('Scale:', T_Scale, 0.001, 1000.0, 'Scale between blender units and voxels'),\
    '',\
    ('Check surface', T_Check, 'Check the meshes for open edges' ),\
    ]

    if not Draw.PupBlock('Blender VTK voxelizer', pup_block):
        return

    voxelize(scn.objects.context, T_Scale.val, T_FName.val, T_Check.val)


def finish(): #http://www.blender.org/documentation/249PythonDoc/Draw-module.html
    # block = []
    # block.append("Finished voxelization.")
    # retval = Draw.PupBlock("Blender VTK voxelizer", block)
    Draw.PupMenu("Finished voxelization.%t")
    print "All done."


	
if __name__ == '__main__':
    main()

