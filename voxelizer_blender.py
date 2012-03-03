#!BPY
# -*- coding: iso-8859-15 -*-

"""
Name: 'Voxelizer'
Blender: 242
Group: 'Object'
Tooltip: 'Voxelizes selected meshes'
"""
__author__ = ["Roman Grothausmann and Julien Gout"]
__version__ = "0"
__bpydoc__ = """\
The script voxelizes slected meshes into a voxel representation and saves it to a MetaFile (*.mhd). The image resolution is chosen one-to-one to blender units and is scaled by the specified factor. Even none closed meshes can be voxelized, possibly with artefacts.
"""

bl_info = {
    "name": "Voxelizer",
    "description": "The script voxelizes slected meshes into a voxel representation and saves it to a MetaFile (*.mhd). The image resolution is chosen one-to-one to blender units and is scaled by the specified factor. Even none closed meshes can be voxelized, possibly with artefacts.",
    "author": "Roman Grothausmann and Julien Gout",
    "version": (1, 1),
    "blender": (2, 60, 0),
    "location": "View3D > Object > Voxelize",
    "warning": "", # used for warning icon and text in addons panel
    #"wiki_url": "http://wiki.blender.org/index.php/Extensions:2.5/Py/",
    #"tracker_url": "http://projects.blender.org/tracker/index.php?" "func=detail&aid=<number>",
    "category": "Object"}

####URLs for voxelization
####This implementaiton uses PolyDataToImageStencil (i.e. link against vtkHybrid) as: http://www.cmake.org/Wiki/VTK/Examples/PolyDataToImageData
####David Doria: vtkVoxelizePolyData: http://www.midasjournal.org/browse/publication/713
#####needs to be loaded as a script in blender and run!

import sys,os
import bpy
#from bpy import Draw, Scene, Window
#from Blender import Draw, Scene, Window


#sys.exit= None ##sys.exit() will quit blender immediately! see bottom of: http://www.blender.org/documentation/blender_python_api_2_61_4/info_gotcha.html
##see also quit_blender(),

# try:
#     import vtk
# except ImportError as error: #changed to Python 3.x syntax
#     sys.stderr.write("Error: %s.\n"%error)
#     sys.stderr.write("Please check if the VTK library for Python is correctly installed.\n")
#     sys.exit("VTK library for Python not found.\n")
#     #Draw.PupMenu("VTK library for Python not found.%t")
#     #return

# try:
#     import VTKBlender
# except ImportError as error:
#     sys.stderr.write("Error: %s.\n"%error)
#     sys.stderr.write("Please check if the VTKBlender library for Python is correctly installed.\n")
#     sys.exit("VTKBlender library for Python not found.\n")
#     #Draw.Exit()
#     #Draw.PupMenu("VTKBlender library for Python not found.%t")
#     #return


##### globals and defaults #####################################################

invocation_name = os.path.basename(sys.argv[0])

(QUIET, VERB) = (0, 1)
verbosity = VERB
check_surface = True

DEFAULT_MHD="voxelizer_out.mhd"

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
        appendFilter.AddInput(polydata)

    appendFilter.Update()
    return appendFilter.GetOutput()
    
def voxelize(selection, scale):    
    # voxelize all objects of the selction according to specified scaling of the blender units
    
    # Get selection boundaries.
    (minX, maxX, minY, maxY, minZ, maxZ) = [int(x*scale) for x in selection.GetBounds()] #convert tuple of floats to ints 
    (minX, maxX, minY, maxY, minZ, maxZ) = (minX-1, maxX+1, minY-1, maxY+1, minZ-1, maxZ+1)
    print_info(VERB, "  Selection bounds are %s\n"%str((minX, maxX, minY, maxY, minZ, maxZ)) ) #dimensions of the resulting image

    # d: Kommentar: Was macht vtkStripper.
    stripper = vtk.vtkStripper()
    stripper.SetInput(selection)
    stripper.Update()

    ps1= 1.0/scale  # pixel size for the stencil, make sure it's a float division!
    ps2= 1.0        # pixel size for the image

    # Convert a surface mesh into an image stencil that can be used to mask an 
    # image with vtkImageStencil.
    polyToStencilFilter = vtk.vtkPolyDataToImageStencil()
    polyToStencilFilter.SetInput(stripper.GetOutput())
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
    stencil.SetBackgroundValue(255.0)
    add_progress_observer(stencil)
    stencil.Update()

    return stencil.GetOutput()
    
class Voxelize(bpy.types.Panel):
    bl_label = "Voxelize"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "object"



    def draw(self, context):
        layout = self.layout
        scn = bpy.context.scene

        row = layout.row()
        row.label(text="Voxelizer")

        layout.prop(scn, "V_fname")
        row = layout.row()
        row.prop(scn, "V_scale")
        row.prop(scn, "V_check_surf")
        layout.operator( "voxelizer.draw_op" )
 

class DrawOperator(bpy.types.Operator):
    '''Voxelize'''
    bl_idname = "object.voxelize"
    bl_label = "Voxelizer"
    bl_options = {'REGISTER', 'UNDO'}

    # bl_idname = "voxelizer.draw_op"
    # bl_label = "Voxelize"
    
    V_fname= bpy.props.StringProperty(
        name="File name", 
        description="File name to save the voxel data in", 
        maxlen = 256, 
        default = DEFAULT_MHD, 
        subtype='FILE_PATH'
        )
    V_scale= bpy.props.FloatProperty(
        name="scale",
        min=0.0001,
        max=1000,
        default=1.0,
        description = "Scale between blender units and voxels"
        )
    V_check_surf= bpy.props.BoolProperty(
        name= "Check surface",
        default= False,
        description= "Check the mesh(es) for open edges"
        )

    def execute(self, context):
        scn = bpy.context.scene
        if not scn.objects.context: #nothing there?
            return


        print_info(VERB, "* Retrieve mesh data from blender.\n")

        scene = bpy.data.scenes.active
        blender_selection = [obj for obj in scene.objects.selected if obj.type == 'Mesh']


        selection = blender2vtk(blender_selection)

        if self.V_check_surf:
            print_info(VERB, "* Check whether selected objects have a closed surface.\n")
            num_open_edges = get_num_open_edges(selection)
            print_info(VERB, "  Found %d open edge(s).\n"%num_open_edges)
            if num_open_edges > 0:
                 print_info(VERB, " -> Voxelization might suffer from artefacts!\n")
                 info_str= "Found %d open edge(s). Voxelization might suffer from artefacts!"%num_open_edges
                 info_str= info_str + "%t|Continue%x0|Stop%x1"
                 # if Draw.PupMenu(info_str):
                 #     print_info(VERB, " --> Voxelization aborted.\n")
                 #     Draw.PupMenu("Voxelization aborted.%t")
                 #     return


        print_info(VERB, "* Voxelize selection.\n")
        image = voxelize(selection, self.V_scale)

        write_image(image, self.V_fname)
        print_info(VERB, "Image has been written to '%s'.\n"%T_FName.val)
        print_info(VERB, "All done.\n")
        #Draw.PupMenu("Finished voxelization.%t")

        return {'FINISHED'}




def register():
#    bpy.utils.register_class(Voxelize)
    bpy.utils.register_class(DrawOperator)


def unregister():
#    bpy.utils.unregister_class(Voxelize)
    bpy.utils.unregister_class(DrawOperator)


# if __name__ == "__main__":
#     register()


if __name__ == "__main__":
#    main()
    bpy.types.Scene.V_fname = bpy.props.StringProperty(name="File name", description="File name to save the voxel data in", maxlen = 256, default = DEFAULT_MHD, subtype='FILE_PATH')
    bpy.types.Scene.V_scale = bpy.props.FloatProperty (name="scale", default=1.0 ,description = "Scale between blender units and voxels")
    bpy.types.Scene.V_check_surf = bpy.props.BoolProperty (name = "Check surface", default=False, description = "Check the mesh(es) for open edges")   
    #bpy.types.Scene.resol = bpy.props.IntProperty   (name="Resolution", default=36,description = "Resolution of Grid")
    #bpy.types.Scene.funca = bpy.props.StringProperty(name="Function R", default="r=sqrt((x-xmax/2)**2+(y-ymax/2)**2)", description = "Function A")
    register()
