#!BPY
# -*- coding: iso-8859-15 -*-

"""
Name: 'Voxelizer_comb'
Blender: 249b
Group: 'Object'
Tooltip: 'Voxelizes selected meshes'
"""
__author__ = ["Roman Grothausmann and Julien Gout"]
__version__ = "1.0"
__bpydoc__ = """\
The script voxelizes slected meshes into a voxel representation and saves it to a MetaFile (*.mhd). The image resolution is chosen one-to-one to blender units and is scaled by the specified factor. Even open meshes can be voxelized, but can result in artefacts.
"""

######builds on voxelizer_blender_04_r4.py and voxelizer_surf_aa_02.cxx
####URLs for voxelization
####This implementaiton uses PolyDataToImageStencil (i.e. link against vtkHybrid) as: http://www.cmake.org/Wiki/VTK/Examples/PolyDataToImageData
####David Doria: vtkVoxelizePolyData: http://www.midasjournal.org/browse/publication/713

import sys,os
import math
import time
import bpy
from Blender import Draw, Scene, Window


#sys.exit= None ##sys.exit() will quit blender immediately! see bottom of: http://www.blender.org/documentation/blender_python_api_2_61_4/info_gotcha.html ## sys.exit= None does not prevent Error: vtkUnsignedCharArray (0x3577e40): Unable to allocate 8036054027 elements of size 1 bytes.
OK_vtk=0
OK_vtkblender=0

try:
    import vtk
    OK_vtk=1
except ImportError, error:
    sys.stderr.write("Error: %s.\n"%error)
    sys.stderr.write("Please check if the vtk library for Python is correctly installed.\n")
    #sys.exit(1)
    #return #return outside function not possible
    OK_vtk=0

try:
    import VTKBlender
    OK_vtkblender=1
except ImportError, error:
    sys.stderr.write("Error: %s.\n"%error)
    sys.stderr.write("Please check if the VTKBlender library for Python is correctly installed.\n")
    #sys.exit(1)
    OK_vtkblender=0

##### globals and defaults #####################################################

invocation_name = os.path.basename(sys.argv[0])

(QUIET, VERB) = (0, 1)
verbosity = VERB
check_surface = True


##### function definitions #####################################################

def print_info(level, message_str):
    global verbosity
    if level <= verbosity: 
        sys.stdout.write(message_str)
        sys.stdout.flush()

def print_vtk_progress(vtkObject, event):
    name = vtkObject.GetClassName()
    progress = vtkObject.GetProgress()
    print_info(VERB, "\r  Progress of %s: %5.1f%%"%(name, 100.0*progress))
    Window.DrawProgressBar(progress, name)

def print_vtk_end(obj, event):
    print_info(VERB, " done.\n")

def add_progress_observer(filter):
    filter.AddObserver("ProgressEvent", print_vtk_progress)
    filter.AddObserver("EndEvent", print_vtk_end)

def get_num_open_edges(sampleMesh):
    """Check mesh surface for open edges."""
    featureEdges = vtk.vtkFeatureEdges()
    featureEdges.FeatureEdgesOff()
    featureEdges.BoundaryEdgesOn()
    featureEdges.NonManifoldEdgesOn()
    featureEdges.SetInput(sampleMesh)
    
    add_progress_observer(featureEdges)
    featureEdges.Update()
    num_open_edges = featureEdges.GetOutput().GetNumberOfCells()
    return num_open_edges

def write_image(image, filename):
    """Write vtk image data to file."""
    aWriter = vtk.vtkMetaImageWriter()
    aWriter.SetInput(image)
    aWriter.SetFileName(filename)
    aWriter.SetFileDimensionality(3) #blender only knows 3D
    aWriter.SetCompression(False)
    add_progress_observer(aWriter)
    aWriter.Write()

def blender2vtk(blender_selection):
    """Convert selected blender meshes to one vtkPolydata object"""
    
    appendFilter = vtk.vtkAppendPolyData()
    polydata = vtk.vtkPolyData()

    print_info(VERB, "  Selection contains %d mesh object(s).\n"%len(blender_selection))

    for meshobject in blender_selection:
        bmesh = meshobject.getData(mesh=1).__copy__()
        # transform local coordinates to world coordinates.
        bmesh.transform(meshobject.matrix, recalc_normals=True)
        polydata = VTKBlender.BlenderToPolyData(bmesh)

        # ## cleanFilter not needed ?
        # cleanFilter= vtk.vtkCleanPolyData()
        # cleanFilter.SetInput(polydata)
        # cleanFilter.ConvertStripsToPolysOn()
        # cleanFilter.ConvertPolysToLinesOn()
        # cleanFilter.ConvertLinesToPointsOn()
        # cleanFilter.PointMergingOn()
        # cleanFilter.PieceInvariantOn()#load all into memory, makes result reproducealbe
        # #add_progress_observer(cleanFilter)
        # cleanFilter.Update()


        # VTKwriter = vtk.vtkXMLPolyDataWriter()#for *.vtp
        # #VTKwriter = vtk.vtkDataSetWriter()#for *.vtk
        # #VTKwriter.SetInputConnection(triangulator.GetOutputPort())
        # VTKwriter.SetInputConnection(cleanFilter.GetOutputPort())
        # #VTKwriter.SetInput(cleanFilter.GetOutput())
        # #VTKwriter.SetInput(polydata)
        # VTKwriter.SetFileName("/tmp/last-polydata_test.vtp")
        # #VTKwriter.SetFileTypeToBinary()#tetgen needs binary, ASCII is default!
        # VTKwriter.Write()
        # VTKwriter.Update()

        appendFilter.AddInput(polydata) #under C++ it is AddInputData(polydata), why?

    appendFilter.Update()

    print_info(VERB, "  NumberOfLines before cleaning %d\n"%appendFilter.GetOutput().GetNumberOfLines())

    ##remove the separatly stored lines from BlenderToPolyData output
    ##vtkFeatureEdges recognises these as non-manifold edges (i.e. they are shared by NO polygon)
    #pdata= vtk.vtkPolyData()
    #pdata= cleanFilter.GetOutput()
    #pdata= appendFilter.GetOutput()
    #pdata.SetLines(None)
    #print_info(VERB, "  NumberOfLines after removing all lines %d\n"%pdata.GetNumberOfLines())
    ##this does the same as pdata= appendFilter.GetOutput(); pdata.SetLines(None) since pdata contains only a "pointer" not a real copy
    appendFilter.GetOutput().SetLines(None) 

    ##vtkcleanFilter needed to merge coincident boundary edges (which ought to be manifold edges), non-manifold edges cannot be removed!
    ##torus from blender <2.50 is build up by not interconnected faces (vtk/voxelizers/voxelizer_vol_aa/test/torus_opened_10.blend) 
    ##while torus from blender >2.60 is build up by interconnected faces (vtk/py/voxelizer/test/test_torus-cup_with_hole/torus_cup-with-hole_01.blend)
    ##vtkGeometryFilter can do something similar
    cleanFilter= vtk.vtkCleanPolyData()
    cleanFilter.SetInputConnection(appendFilter.GetOutputPort())
    #cleanFilter.SetInput(pdata)
    cleanFilter.ConvertStripsToPolysOn()
    cleanFilter.ConvertPolysToLinesOn()
    cleanFilter.ConvertLinesToPointsOn()
    cleanFilter.PointMergingOn()#has to be on for merging boundary edges
    cleanFilter.PieceInvariantOn()#load all into memory, makes result reproducealbe
    #add_progress_observer(cleanFilter)
    cleanFilter.Update()

    print_info(VERB, "  NumberOfLines after cleaning %d\n"%cleanFilter.GetOutput().GetNumberOfLines())

    #del appendFilter #appendFilter.Delete()#under C++
    
    VTKwriter = vtk.vtkXMLPolyDataWriter()#for *.vtp
    #VTKwriter = vtk.vtkDataSetWriter()#for *.vtk
    #VTKwriter.SetInputConnection(triangulator.GetOutputPort())
    #VTKwriter.SetInputConnection(appendFilter.GetOutputPort())
    VTKwriter.SetInputConnection(cleanFilter.GetOutputPort())
    #VTKwriter.SetInput(cleanFilter.GetOutput())
    #VTKwriter.SetInput(polydata)
    VTKwriter.SetFileName("/tmp/last-polydata_test.vtp")
    #VTKwriter.SetFileTypeToBinary()#for vtkDataSetWriter, tetgen needs binary, ASCII is default!
    VTKwriter.SetDataModeToBinary()#for vtkXMLPolyDataWriter
    VTKwriter.Write()
    VTKwriter.Update()


    #return appendFilter.GetOutput()
    return cleanFilter.GetOutput()
    
def fill_holes(selection, hole_size):

    fillHolesFilter= vtk.vtkFillHolesFilter()

    fillHolesFilter.SetInput(selection)
    fillHolesFilter.SetHoleSize(hole_size)
    add_progress_observer(fillHolesFilter)
    fillHolesFilter.Update()
    
    #return fillHolesFilter.GetOutput()

    ## cleanFilter not needed ?
    cleanFilter= vtk.vtkCleanPolyData()
    cleanFilter.SetInputConnection(fillHolesFilter.GetOutputPort())
    add_progress_observer(cleanFilter)
    cleanFilter.Update()

    return cleanFilter.GetOutput()

def voxelizer_vol_naa(selection, scale):
    # voxelize all objects of the selction according to specified scaling of the blender units
    
    # Get selection boundaries.
    (minX, maxX, minY, maxY, minZ, maxZ) = [int(x*scale) for x in selection.GetBounds()] #convert tuple of floats to ints 
    (minX, maxX, minY, maxY, minZ, maxZ) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)
    #(minX_1, maxX_1, minY_1, maxY_1, minZ_1, maxZ_1) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)
    print_info(VERB, "  Selection bounds are %s\n"%str((minX, maxX, minY, maxY, minZ, maxZ)) ) #dimensions of the resulting image

    # # vtkTriangleFilter ment to be used instead? not needed for vtkPolyDataToImageStencil
    # stripper = vtk.vtkStripper()
    # stripper.SetInput(selection)
    # stripper.Update()

    ps1= 1.0/scale  # pixel size for the stencil, make sure it's a float division!
    ps2= 1.0        # pixel size for the image

    # Convert a surface mesh into an image stencil that can be used to mask an 
    # image with vtkImageStencil.
    polyToStencilFilter = vtk.vtkPolyDataToImageStencil()
    #polyToStencilFilter.SetInputConnection(stripper.GetOutputPort())
    #polyToStencilFilter.SetInput(stripper.GetOutput())
    polyToStencilFilter.SetInput(selection)
    polyToStencilFilter.SetOutputWholeExtent(minX, maxX, minY, maxY, minZ, maxZ)
    polyToStencilFilter.SetOutputSpacing(ps1, ps1, ps1)
    polyToStencilFilter.SetOutputOrigin(0.0, 0.0, 0.0)
    add_progress_observer(polyToStencilFilter)
    polyToStencilFilter.Update()
    
    # Create an empty (3D) image of appropriate size.
    image = vtk.vtkImageData();
    image.SetSpacing(ps2, ps2, ps2);
    image.SetOrigin(0.0, 0.0, 0.0);
    image.SetExtent(minX, maxX, minY, maxY, minZ, maxZ);
    image.SetScalarTypeToUnsignedChar();
    image.AllocateScalars(); #d: this causes blender to crash if not enough space can be allocated; how can we cach this C-error in Python to keep at least blender alive?
    ##see patch: http://vtk.1045678.n5.nabble.com/Re-patch-for-turning-almost-all-VTK-errors-into-Python-exceptions-IMPROVED-td1251918.html
    # Mask the empty image with the image stencil.
    stencil = vtk.vtkImageStencil()
    stencil.SetInput(image)
    stencil.SetStencil(polyToStencilFilter.GetOutput())
    stencil.ReverseStencilOn()
    stencil.SetBackgroundValue(255)

    add_progress_observer(stencil)
    stencil.Update()

    return stencil.GetOutput()


def voxelizer_surf_naa_vtkImplicitModeller(selection, scale, dist):
    # voxelize all objects of the selction according to specified scaling of the blender units
    
    # Get selection boundaries.
    (minX, maxX, minY, maxY, minZ, maxZ) = [int(x*scale) for x in selection.GetBounds()] #convert tuple of floats to ints 
    (minX, maxX, minY, maxY, minZ, maxZ) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)
    #(minX_1, maxX_1, minY_1, maxY_1, minZ_1, maxZ_1) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)
    print_info(VERB, "  Selection bounds are %s\n"%str((minX, maxX, minY, maxY, minZ, maxZ)) ) #dimensions of the resulting image

    if (dist < 0):
        maxDistance= -dist/scale #SetMaximumDistance expects distance in mesh units, not output voxel size
    else:
        maxDistance= dist
    #print_info(VERB, " maxDistance is %f\n"%(maxDistance)) #"thickness" of walls in output
   
    voxelizer = vtk.vtkImplicitModeller()

    voxelizer.SetInput(selection)
    voxelizer.SetSampleDimensions((-minX+maxX),(-minY+maxY),(-minZ+maxZ))
    print_info(VERB, "  SampleDimensions are %s\n"%str(((-minX+maxX),(-minY+maxY),(-minZ+maxZ)))) #dimensions of the resulting image
    #voxelizer.SetModelBounds(minX, maxX, minY, maxY, minZ, maxZ)
    voxelizer.SetMaximumDistance(maxDistance) 
    #print_info(VERB, " voxelizer.GetMaximumDistance is %f\n"%(voxelizer.GetMaximumDistance())) #"thickness" of walls in output
    #voxelizer.ScaleToMaximumDistanceOn()
    #voxelizer.ScaleToMaximumDistanceOff()
    #voxelizer.SetOutputScalarTypeToUnsignedChar()
    voxelizer.CappingOff() 
    #voxelizer.SetCapValue() #The CapValue is also used as an initial distance value at each point in the dataset.
    voxelizer.SetAdjustDistance(0)
    #voxelizer.SetProcessModeToPerCell()
    voxelizer.SetProcessModeToPerVoxel() #only PerVoxel is multithreaded
    #print voxelizer

    add_progress_observer(voxelizer)
    voxelizer.Update()

    thresholder = vtk.vtkImageThreshold()
    thresholder.SetInputConnection(voxelizer.GetOutputPort())
    thresholder.ThresholdByLower(maxDistance)
    thresholder.SetOutputScalarTypeToUnsignedChar()
    thresholder.SetOutValue(255)
    thresholder.SetInValue(0)

    add_progress_observer(thresholder)
    thresholder.Update()

    return thresholder.GetOutput()


def voxelizer_surf_naa_vtkVoxelModeller(selection, scale):
    # voxelize all objects of the selction according to specified scaling of the blender units
    
    # Get selection boundaries.
    (OminX, OmaxX, OminY, OmaxY, OminZ, OmaxZ) = [x for x in selection.GetBounds()] #convert tuple of floats to ints 
    (minX, maxX, minY, maxY, minZ, maxZ) = [int(x*scale) for x in selection.GetBounds()] #scale and convert tuple of floats to ints 
    (minX, maxX, minY, maxY, minZ, maxZ) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)
    print_info(VERB, "  Selection bounds are %s\n"%str((minX, maxX, minY, maxY, minZ, maxZ)) ) #dimensions of the resulting image

    voxelizer = vtk.vtkVoxelModeller()

    voxelizer.SetInput(selection)
    voxelizer.SetModelBounds(OminX, OmaxX, OminY, OmaxY, OminZ, OmaxZ)#(minX, maxX, minY, maxY, minZ, maxZ)
    voxelizer.SetSampleDimensions((-minX+maxX),(-minY+maxY),(-minZ+maxZ))
    print_info(VERB, "  SampleDimensions are %s\n"%str(((-minX+maxX),(-minY+maxY),(-minZ+maxZ)))) #dimensions of the resulting image
    #voxelizer.SetMaximumDistance(10.0)	#seems to have no effect!
    voxelizer.SetForegroundValue(255)
    voxelizer.SetScalarTypeToUnsignedChar() #needs version of VTK > 5.4
    #voxelizer.CappingOn() #The outer boundary of the structured point set can be assigned a particular value. outer boundary == convex hull ???
    #voxelizer.SetCapValue() #The CapValue is also used as an initial distance value at each point in the dataset.

    add_progress_observer(voxelizer)
    voxelizer.Update()

    return voxelizer.GetOutput()
 

def voxelizer_surf_aa(selection, scale, dist):
    # voxelize all objects of the selction according to specified scaling of the blender units
    
    # Get selection boundaries.
    (minX, maxX, minY, maxY, minZ, maxZ) = [int(x*scale) for x in selection.GetBounds()] #convert tuple of floats to ints 
    (minX, maxX, minY, maxY, minZ, maxZ) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)
    #(minX_1, maxX_1, minY_1, maxY_1, minZ_1, maxZ_1) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)
    print_info(VERB, "  Selection bounds are %s\n"%str((minX, maxX, minY, maxY, minZ, maxZ)) ) #dimensions of the resulting image

    if (dist < 0):
        maxDistance= -dist/scale #SetMaximumDistance expects distance in mesh units, not output voxel size
    else:
        maxDistance= dist
    #print_info(VERB, " maxDistance is %f\n"%(maxDistance)) #"thickness" of walls in output
   
    voxelizer = vtk.vtkImplicitModeller()

    voxelizer.SetInput(selection)
    voxelizer.SetSampleDimensions((-minX+maxX),(-minY+maxY),(-minZ+maxZ))
    print_info(VERB, "  SampleDimensions are %s\n"%str(((-minX+maxX),(-minY+maxY),(-minZ+maxZ)))) #dimensions of the resulting image
    #voxelizer.SetModelBounds(minX, maxX, minY, maxY, minZ, maxZ)
    voxelizer.SetMaximumDistance(maxDistance) 
    #print_info(VERB, " voxelizer.GetMaximumDistance is %f\n"%(voxelizer.GetMaximumDistance())) #"thickness" of walls in output
    voxelizer.ScaleToMaximumDistanceOn()
    #voxelizer.ScaleToMaximumDistanceOff()
    voxelizer.SetOutputScalarTypeToUnsignedChar()
    voxelizer.CappingOff() 
    #voxelizer.SetCapValue() #The CapValue is also used as an initial distance value at each point in the dataset.
    voxelizer.SetAdjustDistance(0)
    #voxelizer.SetProcessModeToPerCell()
    voxelizer.SetProcessModeToPerVoxel() #only PerVoxel is multithreaded
    #print voxelizer

    add_progress_observer(voxelizer)
    voxelizer.Update()

    return voxelizer.GetOutput()


def voxelizer_vol_aa(selection, scale): #vtkPartialVolumeModeller not yet included in standart vtk release

    # Get selection boundaries.
    (minX, maxX, minY, maxY, minZ, maxZ) = [int(x*scale) for x in selection.GetBounds()] #convert tuple of floats to ints 
    (minX, maxX, minY, maxY, minZ, maxZ) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)
    #(minX_1, maxX_1, minY_1, maxY_1, minZ_1, maxZ_1) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)
    print_info(VERB, "  Selection bounds are %s\n"%str((minX, maxX, minY, maxY, minZ, maxZ)) ) #dimensions of the resulting image

    # ##build up a vtkUnstructuredGrid from vtkPolyData by tetrahedralization with vtkDelaunay3D
    # converter = vtk.vtkDelaunay3D()

    # converter.SetInput(selection)

    # add_progress_observer(converter)
    # converter.Update()

    ##build up a vtkUnstructuredGrid from vtkPolyData by tetrahedralization with tetgen
    
    tetgen_in_fn="/tmp/voxelizer-tetgen_in.vtk"
    tetgen_out_fn="/tmp/voxelizer-tetgen_in.1.vtk"

    vtkPartialVolumeModeller_progam="voxelizer_aa_06_for_blender-voxelizer"

    ##tetgen can only handle triangles, blender also supports quads
    triangulator= vtk.vtkTriangleFilter()
    triangulator.SetInput(selection)
    triangulator.Update()

    # ## cleanFilter not needed ?
    # cleanFilter= vtk.vtkCleanPolyData()
    # cleanFilter.SetInputConnection(triangulator.GetOutputPort())
    # cleanFilter.ConvertStripsToPolysOn()
    # cleanFilter.ConvertPolysToLinesOn()
    # cleanFilter.ConvertLinesToPointsOn()
    # cleanFilter.PointMergingOn()
    # cleanFilter.PieceInvariantOn()#load all into memory, makes result reproducealbe
    # #add_progress_observer(cleanFilter)
    # cleanFilter.Update()

    #selection= cleanFilter.GetOutput()
    selection= triangulator.GetOutput()
    # num_open_edges = get_num_open_edges(selection)
    # if num_open_edges > 0:
    #     print_info(VERB, "extra: Found %d open edge(s) after filling holes. This should not happen\n"%num_open_edges)
    #     Draw.PupMenu("extra: Found %d open edge(s) after filling holes. This should not happen. Voxelization aborted.%%t"%num_open_edges)
    # else:
    #     print_info(VERB, "extra: Found no open edges after filling holes.\n")
    #     Draw.PupMenu("extra: Found no open edges after filling holes.")

    #VTKwriter = vtk.vtkXMLPolyDataWriter()#for *.vtp
    VTKwriter = vtk.vtkDataSetWriter()#for *.vtk
    #VTKwriter.SetInputConnection(triangulator.GetOutputPort())
    #VTKwriter.SetInputConnection(cleanFilter.GetOutputPort())
    #VTKwriter.SetInput(cleanFilter.GetOutput())
    VTKwriter.SetInput(selection)
    VTKwriter.SetFileName(tetgen_in_fn)
    VTKwriter.SetFileTypeToBinary()#tetgen needs binary, ASCII is default!
    VTKwriter.Write()
    VTKwriter.Update()

    ####Now run tetgen externally
    
    cmd= "tetgen -q -K -BNEF -Q" + " " + tetgen_in_fn #-d creates convex hull!!!
    print cmd
    sys.stdout.flush()

    ret= os.system(cmd)
    if (ret): 
        print "Voxelization failed! Return value of tetgen: %d"%ret
        #sys.exit(1)
        return

    # cmd= vtkPartialVolumeModeller_progam + " " + tetgen_out_fn + " " + fn_out +  " %d %d %d"%(-minX+maxX, -minY+maxY, -minZ+maxZ)
    # print cmd
    # sys.stdout.flush()

    # ret= os.system(cmd)
    # if (ret): 
    #     print "Voxelization failed! Return value of " + vtkPartialVolumeModeller_progam + ": %d"%ret
    #     #sys.exit(1)
    #     return

    # return 

    ##read in tetgen output
    #VTKreader = vtkXMLPolyDataReader()#for *.vtp
    VTKreader = vtk.vtkDataSetReader()#for *.vtk
    VTKreader.SetFileName(tetgen_out_fn)
    VTKreader.Update()
    print_info(VERB, "  Read %s\n"%tetgen_out_fn)

    ##do the voxelization with vtkPartialVolumeModeller
    voxelizer = vtk.vtkPartialVolumeModeller()

    voxelizer.SetModelBounds(selection.GetBounds())
    voxelizer.SetSampleDimensions((-minX+maxX),(-minY+maxY),(-minZ+maxZ))
    print_info(VERB, "  SampleDimensions are %s\n"%str(((-minX+maxX),(-minY+maxY),(-minZ+maxZ)))) #dimensions of the resulting image
    #voxelizer.SetInputConnection(converter.GetOutputPort())
    voxelizer.SetInputConnection(VTKreader.GetOutputPort())

    add_progress_observer(voxelizer)
    voxelizer.Update()

    ##Scale values to range necessary for image file formats.
    shiftScale = vtk.vtkImageShiftScale()
    shiftScale.SetShift(0.0)
    shiftScale.SetScale(255.0)
    shiftScale.SetOutputScalarTypeToUnsignedChar()
    shiftScale.SetInputConnection(voxelizer.GetOutputPort())

    return shiftScale.GetOutput()



def main():
    print
    scn = Scene.GetCurrent()
    if not scn.objects.context:
        return

    #x=Draw.PupMenu('Blender VTK voxelizer%t|1: filled|2: surface only (quick)|3: surface only (artefact-free)|4: surface only ("anti-aliased")')
    x=Draw.PupMenu('Blender VTK voxelizer%t|1: filled|2: surface only (quick)|3: surface only (artefact-free)|4: surface only ("anti-aliased")|5: filled ("anti-aliased")') #filled ("anti-aliased") not yet wrapped for python
	#print x
    ts=time.time()

    # Create default Button objects.
    T_FName = Draw.Create("voxelizer_out.mhd")
    T_Scale = Draw.Create(1.0)   
    T_Holes = Draw.Create(10.0)   
    T_Check = Draw.Create(0)     
    T_Dist  = Draw.Create(-0.7)


    if   x==1:
        T_Check.val= 1
        pup_block = [\
        ('Name:',  T_FName, 0, 399, 'File name to save the voxel data in' ),\
        ('Scale:', T_Scale, 0.001, 1000000.0, 'Scale between blender units and voxels'),\
        '',\
        ('Check surface', T_Check, 'Check the meshes for open edges' ),\
        ]
         
    elif x==3:
        T_Check.val= 0
        pup_block = [\
        ('Name:',  T_FName, 0, 399, 'File name to save the voxel data in' ),\
        ('Scale:', T_Scale, 0.001, 1000000.0, 'Scale between blender units and voxels'),\
        '',\
        ('Check surface', T_Check, 'Check the meshes for open edges' ),\
        ]

    elif x==2 or x==4:
        T_Check.val= 0
        pup_block = [\
        ('Name:',  T_FName, 0, 399, 'File name to save the voxel data in' ),\
        ('Scale:', T_Scale, 0.001, 1000000.0, 'Scale between blender units and voxels'),\
        ('Thickness:', T_Dist, -1000.0, 1000.0, 'Voxlize up to this thickness (> 0: mesh units, < 0: voxel units; only used for choice 2 or 4)'),\
        '',\
        ('Check surface', T_Check, 'Check the meshes for open edges' ),\
        ]
        
    elif x==5: 
        T_Check.val= 1
        pup_block = [\
        ('Name:',  T_FName, 0, 399, 'File name to save the voxel data in' ),\
        ('Scale:', T_Scale, 0.001, 1000000.0, 'Scale between blender units and voxels'),\
        '',\
        ('Check surface', T_Check, 'Check the meshes for open edges' ),\
        ]
         
    else:
         pup_block = [\
        ('Name:',  T_FName, 0, 399, 'File name to save the voxel data in' ),\
        ('Scale:', T_Scale, 0.001, 1000000.0, 'Scale between blender units and voxels'),\
        ]
       


    if not Draw.PupBlock('Blender VTK voxelizer', pup_block):
        return

    print_info(VERB, "* Retrieve mesh data from blender.\n")

    scene = bpy.data.scenes.active
    blender_selection = [obj for obj in scene.objects.selected if obj.type == 'Mesh']


    selection = blender2vtk(blender_selection)
    
    if T_Check.val:
        print_info(VERB, "* Check whether selected objects have a closed surface.\n")
        num_open_edges = get_num_open_edges(selection)
        print_info(VERB, "  Found %d open edge(s).\n"%num_open_edges)
        if num_open_edges > 0:
            if x==1:
                print_info(VERB, " -> Voxelization might suffer from artefacts!\n")
                info_str= "Found %d open edge(s). Voxelization might suffer from artefacts!%%t|Continue%%x0|Fill holes%%x1|Stop%%x2"%num_open_edges
            else:
                info_str= "Found %d open edge(s).%%t|Continue%%x0|Fill holes%%x1|Stop%%x2"%num_open_edges

            choice= Draw.PupMenu(info_str)
            if choice==1:

                pup_block = [\
                ('Hole radius:', T_Holes, 0.0, 1000000.0, 'Fill holes up to this radius.'),\
                ]
 
                while(1):
                    if not Draw.PupBlock('Specify hole radius', pup_block):
                        return

                    selection= fill_holes(selection, T_Holes.val)
                    num_open_edges = get_num_open_edges(selection)
                    if num_open_edges > 0:
                        print_info(VERB, " Found %d open edge(s) after filling holes.\n"%num_open_edges)
                        choice2= Draw.PupMenu("Found %d open edge(s) after filling holes.%%t|Continue%%x0|Fill holes again%%x1"%num_open_edges)
                        if choice2==0:
                            break
                    else:
                        print_info(VERB, " Found no open edges after filling holes.\n")
                        Draw.PupMenu("Found no open edges after filling holes.")
                        break
            #elif choice==2:
            elif choice!=0:
                print_info(VERB, " --> Voxelization aborted.\n")
                Draw.PupMenu("Voxelization aborted.%t")
                return
        else:
            Draw.PupMenu("Found no open edges.")
 
             
         
    Window.WaitCursor(1)
    print_info(VERB, "* Voxelizing selection.\n")

    if   x==1:
        image= voxelizer_vol_naa(selection, T_Scale.val)
        Window.WaitCursor(0)
        Draw.PupMenu("Increasing the scale factor can help if the result contains artefacts.%t|Continue")   
    elif x==2:
        image= voxelizer_surf_naa_vtkImplicitModeller(selection, T_Scale.val, T_Dist.val)
    elif x==3:
        image= voxelizer_surf_naa_vtkVoxelModeller(selection, T_Scale.val)
    elif x==4:
        image= voxelizer_surf_aa(selection, T_Scale.val, T_Dist.val)
    elif x==5: 
        image= voxelizer_vol_aa(selection, T_Scale.val)
    
    if not image:
        print_info(VERB, "Voxelization failed!\n")
        Draw.PupMenu("Voxelization failed!%t|OK")  
    else:
        write_image(image, T_FName.val)
        print_info(VERB, "Image has been written to '%s'.\n"%T_FName.val)
        print_info(VERB, "Script Execution Time: %f\n"%(time.time()-ts))
        Window.WaitCursor(0)
        print_info(VERB, "Finished voxelization.\n")
        Draw.PupMenu("Finished voxelization.%t")


if OK_vtkblender and OK_vtk and __name__ == '__main__':
    main()
else:
    Draw.PupMenu("Dependencies not met (see console). Voxelization aborted.%t")
