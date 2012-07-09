#!BPY
# -*- coding: iso-8859-15 -*-

"""
Name: 'Voxelizer_surf_naa'
Blender: 249b
Group: 'Object'
Tooltip: 'Voxelizes selected meshe surfaces'
"""
__author__ = ["Roman Grothausmann and Julien Gout"]
__version__ = "0"
__bpydoc__ = """\
The script voxelizes slected meshe surfacess into a voxel representation and saves it to a MetaFile (*.mhd). The image resolution is chosen one-to-one to blender units and is scaled by the specified factor. Even none closed meshes can be voxelized, possibly with artefacts.
"""

########builds on voxelizer_blender_surf_aa_01.py
########uses vtkVoxelModeller which shows no artefacts in output but is much slower than vtkImplicitModeller
########changed to vtkImplicitModeller thresholded at 0.5 which should correspond to the output of vtkVoxelModeller but might suffer from artefacts
######builds on voxelizer_blender_04_r4.py and voxelizer_surf_aa_02.cxx
####URLs for voxelization
####This implementaiton uses PolyDataToImageStencil (i.e. link against vtkHybrid) as: http://www.cmake.org/Wiki/VTK/Examples/PolyDataToImageData
####David Doria: vtkVoxelizePolyData: http://www.midasjournal.org/browse/publication/713

import sys,os
import bpy
from Blender import Draw, Scene, Window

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
    #aWriter.SetCompression(True)#compressed files cannot be opend by imagej importer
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
        appendFilter.AddInput(polydata)

    appendFilter.Update()
    return appendFilter.GetOutput()
    
def voxelize(selection, scale):    
    # voxelize all objects of the selction according to specified scaling of the blender units
    
    # Get selection boundaries.
    (OminX, OmaxX, OminY, OmaxY, OminZ, OmaxZ) = [x for x in selection.GetBounds()] #convert tuple of floats to ints 
    (minX, maxX, minY, maxY, minZ, maxZ) = [int(x*scale) for x in selection.GetBounds()] #convert tuple of floats to ints 
    (minX, maxX, minY, maxY, minZ, maxZ) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)
    print_info(VERB, "  Selection bounds are %s\n"%str((minX, maxX, minY, maxY, minZ, maxZ)) ) #dimensions of the resulting image

    # d: Kommentar: Was macht vtkStripper.
    stripper = vtk.vtkStripper()
    stripper.SetInput(selection)
    stripper.Update()

    ps1= 1.0/scale  # pixel size for the stencil, make sure it's a float division!
    ps2= 1.0        # pixel size for the image

    # # Convert a surface mesh into an image stencil that can be used to mask an 
    # # image with vtkImageStencil.
    # polyToStencilFilter = vtk.vtkPolyDataToImageStencil()
    # polyToStencilFilter.SetInput(stripper.GetOutput())
    # polyToStencilFilter.SetOutputWholeExtent(minX, maxX, minY, maxY, minZ, maxZ)
    # polyToStencilFilter.SetOutputSpacing(ps1, ps1, ps1)
    # polyToStencilFilter.SetOutputOrigin(0.0, 0.0, 0.0)
    # add_progress_observer(polyToStencilFilter)
    # polyToStencilFilter.Update()
    
    # # Create an empty (3D) image of appropriate size.
    # image = vtk.vtkImageData();
    # image.SetSpacing(ps2, ps2, ps2);
    # image.SetOrigin(0.0, 0.0, 0.0);
    # image.SetExtent(minX, maxX, minY, maxY, minZ, maxZ);
    # image.SetScalarTypeToUnsignedChar();
    # image.AllocateScalars(); #d: this causes blender to crash if not enough space can be allocated; how can we cach this C-error in Python to keep at least blender alive?
    # ##see patch: http://vtk.1045678.n5.nabble.com/Re-patch-for-turning-almost-all-VTK-errors-into-Python-exceptions-IMPROVED-td1251918.html
    # # Mask the empty image with the image stencil.
    # stencil = vtk.vtkImageStencil()
    # stencil.SetInput(image)
    # stencil.SetStencil(polyToStencilFilter.GetOutput())
    # stencil.ReverseStencilOn()
    # stencil.SetBackgroundValue(255.0)
    # add_progress_observer(stencil)
    # stencil.Update()


    # voxelizer = vtk.vtkVoxelModeller()

    # #voxelizer.SetInputConnection(stripper.GetOutput())
    # #voxelizer.SetInput(stripper.GetOutput())
    # voxelizer.SetInput(selection)
    # voxelizer.SetModelBounds(OminX, OmaxX, OminY, OmaxY, OminZ, OmaxZ)#(minX, maxX, minY, maxY, minZ, maxZ)
    # voxelizer.SetSampleDimensions((-minX+maxX),(-minY+maxY),(-minZ+maxZ))
    # print_info(VERB, "  SampleDimensions are %s\n"%str(((-minX+maxX),(-minY+maxY),(-minZ+maxZ)))) #dimensions of the resulting image
    # #voxelizer.SetMaximumDistance(10.0)	#seems to have no effect!
    # voxelizer.SetForegroundValue(255)
    # voxelizer.SetScalarTypeToUnsignedChar() #needs version of VTK > 5.4
    # #voxelizer.CappingOn() #The outer boundary of the structured point set can be assigned a particular value. outer boundary == convex hull ???
    # #voxelizer.SetCapValue() #The CapValue is also used as an initial distance value at each point in the dataset.

    maxDistance= 0.5/scale #SetMaximumDistance expects distance in mesh units, not output voxel size

    voxelizer = vtk.vtkImplicitModeller()

    #voxelizer.SetInputConnection(stripper.GetOutput())
    #voxelizer.SetInput(stripper.GetOutput())
    voxelizer.SetInput(selection)
    #voxelizer.SetSampleDimensions(100,100,100)
    voxelizer.SetSampleDimensions((-minX+maxX),(-minY+maxY),(-minZ+maxZ))
    print_info(VERB, "  SampleDimensions are %s\n"%str(((-minX+maxX),(-minY+maxY),(-minZ+maxZ)))) #dimensions of the resulting image
    #voxelizer.SetModelBounds(minX, maxX, minY, maxY, minZ, maxZ)
    #voxelizer.SetMaximumDistance(maxDistance) 
    #voxelizer.SetMaximumDistance(maxDistance*maxDistance) #for some reason vtkImplicitModeller voxels up to around maxDistance*10. Why?
    voxelizer.SetMaximumDistance(maxDistance/1.4142135/10) #for some reason vtkImplicitModeller voxels up to around maxDistance*10. Why?
    #voxelizer.ScaleToMaximumDistanceOn()
    #voxelizer.SetOutputScalarTypeToUnsignedChar()
    #voxelizer.CappingOn() #The outer boundary of the structured point set can be assigned a particular value. outer boundary == convex hull ???
    #voxelizer.SetCapValue() #The CapValue is also used as an initial distance value at each point in the dataset.
    #voxelizer.SetAdjustDistance #useful to avoid +/-1 of bonds as done above?
    #voxelizer.SetProcessModeToPerCell()
    voxelizer.SetProcessModeToPerVoxel() #only PerVoxel is multithreaded
    #voxelizer.SetNumberOfThreads(4) #not needed

    add_progress_observer(voxelizer)
    voxelizer.Update()

    thresholder = vtk.vtkImageThreshold()
    thresholder.SetInputConnection(voxelizer.GetOutputPort())
    thresholder.ThresholdByLower(maxDistance)
    thresholder.SetOutputScalarTypeToUnsignedChar()
    thresholder.SetOutValue(255)
    thresholder.SetInValue(0)
    thresholder.Update()

    return thresholder.GetOutput()
    

def main():
    print
    scn = Scene.GetCurrent()
    if not scn.objects.context:
        return

    # Create default Button objects.
    T_FName = Draw.Create("voxelizer_surf_naa_out.mhd")
    T_Scale = Draw.Create(1.0)   
    T_Check = Draw.Create(1)     

    pup_block = [\
    ('Name:',  T_FName, 0, 399, 'File name to save the voxel data in' ),\
    ('Scale:', T_Scale, 0.001, 1000.0, 'Scale between blender units and voxels'),\
    '',\
    ('Check surface', T_Check, 'Check the meshes for open edges' ),\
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
             print_info(VERB, " -> Voxelization might suffer from artefacts!\n")
             info_str= "Found %d open edge(s). Voxelization might suffer from artefacts!"%num_open_edges
             info_str= info_str + "%t|Continue%x0|Stop%x1"
             if Draw.PupMenu(info_str):
                 print_info(VERB, " --> Voxelization aborted.\n")
                 Draw.PupMenu("Voxelization aborted.%t")
                 return
             
         
    print_info(VERB, "* Voxelize selection.\n")
    image = voxelize(selection, T_Scale.val)
    
    write_image(image, T_FName.val)
    print_info(VERB, "Image has been written to '%s'.\n"%T_FName.val)
    print_info(VERB, "All done.\n")
    Draw.PupMenu("Finished voxelization.%t")


if __name__ == '__main__':
    main()

