# -*- coding: utf-8 -*-

###voxelizer_01.py --xyz 100 sphere_radius6_orig000.vtp
###really takes ages... 
###better use ITK (http://www.vtk.org/pipermail/vtkusers/2010-April/108431.html)
##01: modified to write TIFs
##voxlizer does not properly report progress, i.e. a progress event for each voxelized voxel?!
##only voxelizes surface NOT the inside
##03: modified to use vtkPolyDataToImageStencil and vtkImageStencil to voxelize also the inside

#Copyright 2010 by Julien Gout
#
#This program is free software: you can redistribute it and/or modify
#it under the terms of the GNU General Public License as published by
#the Free Software Foundation, either version 3 of the License, or
#(at your option) any later version.
#
#This program is distributed in the hope that it will be useful,
#but WITHOUT ANY WARRANTY; without even the implied warranty of
#MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#GNU General Public License for more details.
#
#You should have received a copy of the GNU General Public License
#along with this program.  If not, see <http:www.gnu.org/licenses/>.

"""
Author: Julien Gout <char('kvmjfo/hpvuAhpphmfnbjm/dpn'-1)>
Organisation: Helmholtz-Center-Berlin, Germany

TODO:
    
DONE:
    
"""

import sys
import os
import math
import optparse
import time
import pickle       #to save/load python variables from file
#import pdb         #python debugger (python -m pdb ell_ori.py)
try:
    import vtk
except ImportError, error:
    sys.stderr.write("Error: %s.\n"%error)
    sys.stderr.write("Please check if the vtk library for Python is correctly installed.\n")
    sys.exit(1)


##### globals and defaults #####################################################

timer               = [time.time()]
invocation_name     = os.path.basename(sys.argv[0])
usage               = ("usage: %s [options] SAMPLE_FILE\n\n"%
                       invocation_name + 
                       "Transform (voxelize) a closed surface mesh into volume graphics.\n\n" + 
                       "Helmholtz-Zentrum Berlin for Materials and Energy GmbH\n" +
                       "Roman Grothausmann and Julien Gout (2010)")
(QUIET, VERB)       = (0, 1)
verbosity           = QUIET
ellipsoids_file     = ""
sample_file         = ""
out_file            = ""
overwrite_outfile   = False
resolution          = [3, 3, 3]
check_surface       = True

##### function definitions #####################################################

def print_info(level, message_str):
    global verbosity
    if level <= verbosity: sys.stdout.write(message_str); sys.stdout.flush()

def print_vtk_progress(obj, event):
    #print_info(VERB, "  %.1f%%\r"%(100.0*obj.GetProgress()))
    print_info(VERB, " %5.1f%%\b\b\b\b\b\b\b"%(100.0*obj.GetProgress()))

def tic():
    global timer
    timer.append(time.time())
    return timer[-1]

def toc():
    global timer
    if len(timer) < 2:
        return time.time() - timer[0]
    else:
        return time.time() - timer.pop()

def parse_opts(argv, parser):
    global verbosity
    global out_file
    global overwrite_outfile
    global resolution
    global check_surface

    parser.add_option("-v", "--verbose", dest="verbose", 
                      action="store_true", default=False,
                      help="print_info(VERB, status messages to stdout")
    parser.add_option("-o", "--output", dest="out_file",
                      type="string", metavar="FILE",
                      help="specify output file FILE. The default is \
                            SAMPLE_FILE with the replaced extension '.vol.vtk'.")
    parser.add_option("-f", "--force-overwrite", dest="overwrite_outfile", 
                      action="store_true", default=False,
                      help="overwrite any pre existing file with output file.")
    parser.add_option("--xyz", dest="xyz", type="int", metavar="VALUE",
                      help="Set x, y and z resolution for the output volume to value VALUE.")
    parser.add_option("-x", dest="x", type="int", metavar="VALUE",
                      help="Set x resolution for the output volume to value VALUE.")
    parser.add_option("-y", dest="y", type="int", metavar="VALUE",
                      help="Set y resolution for the output volume to value VALUE.")
    parser.add_option("-z", dest="z", type="int", metavar="VALUE",
                      help="Set z resolution for the output volume to value VALUE.")
    parser.add_option("--no-surface-check", dest="check_surface", 
                      action="store_false", default=True,
                      help="disable closed surface check for sample mesh. This is is highly unadvisable though since the algortihm can not determine whether a point is inside or outside for an open surface. Only set this if you are absolutely sure what you are dealing with.")
    
    (options, args)   = parser.parse_args(argv)
    verbosity         = options.verbose and VERB or QUIET
    out_file          = options.out_file
    overwrite_outfile = options.overwrite_outfile
    check_surface     = options.check_surface
    if options.xyz:
        resolution    = [options.xyz, options.xyz, options.xyz]
    if options.x:
        resolution[0] = options.x
    if options.y:
        resolution[1] = options.y
    if options.z:
        resolution[2] = options.z
    return args     # return postional (mendatory) arguments

def load_vtk_mesh(file_name, print_vtk_progress=None):
    """
    Load sample mesh as vtkPolyData from file with vtkXMLPolyData format.
    """
    #fileReader = vtk.vtkXMLPolyDataReader()
    #fileReader = vtk.vtkUnstructuredGridReader()
    fileReader = vtk.vtkXMLUnstructuredGridReader()
    fileReader.SetFileName(file_name)
    if print_vtk_progress:
        fileReader.AddObserver("ProgressEvent", print_vtk_progress)
    fileReader.Update()
    return fileReader.GetOutput()
    
def get_num_open_edges(sampleMesh, print_vtk_progress=None):
    """Check mesh surface for open edges."""
    featureEdges = vtk.vtkFeatureEdges()
    featureEdges.FeatureEdgesOff()
    featureEdges.BoundaryEdgesOn()
    featureEdges.NonManifoldEdgesOn()
    featureEdges.SetInput(sampleMesh)
    if print_vtk_progress:
        featureEdges.AddObserver("ProgressEvent", print_vtk_progress)
    featureEdges.Update()
    num_open_edges = featureEdges.GetOutput().GetNumberOfCells()
    return num_open_edges
    
def vadd(vec1, vec2):
    assert(len(vec1) == len(vec2))
    return [x + y for x,y in zip(vec1,vec2)]
    
##### begin main program #######################################################

def main():
    global VERB, QUIET, verbosity
    global timer
    global usage
    global ellipsoids_file, sample_file, out_file
    global overwrite_outfile
    global resolution
    global check_surface

    sampleMesh = vtk.vtkPolyData()

    ### check for command line arguments
    parser = optparse.OptionParser(usage=usage)
    args = parse_opts(sys.argv, parser)
    if len(args) < 2:
        parser.print_help()
        sys.exit(1)
    sample_file = args[1]
    particle_file_tab = args[2:]

    if not out_file:
        (root, ext) = os.path.splitext(sample_file)
        #out_file = root + ".vol.vtk"
        #out_file = root + ".tif"
        out_file = root
        print_info(VERB, "Warning: No ouput file specified. Using '%s' as output file.\n"%out_file)
    if os.path.exists(out_file) and not overwrite_outfile:
        sys.stderr.write("Error: Out file '%s' already exits! Use option '-f' to overwrite.\n"%out_file)
        sys.exit(1)

    ### load sample mesh
    print_info(VERB, "* Load sample mesh from '%s' (%.1fMB).\n"%
               (os.path.basename(sample_file), os.path.getsize(sample_file) / (1024.0**2)))
    try:
        sampleMesh = load_vtk_mesh(sample_file, print_vtk_progress)
    except IOError, error:
        sys.stderr.write("Error: Sample mesh file missing!\n")
        sys.stderr.write("%s: '%s'\n"%(error.strerror, sample_file))
        sys.exit(1)
    print_info(VERB, "  Done. Mesh contains %d cells.\n"%sampleMesh.GetNumberOfCells())

    ### Check whether sample mesh is a closed surface.
    if check_surface:
        print_info(VERB, "* Check whether sample mesh is a closed surface.\n")
        num_open_edges = get_num_open_edges(sampleMesh, print_vtk_progress)
        print_info(VERB, "  Done. Found %d open edges.\n"%num_open_edges)

    print_info(VERB, "* Voxelize mesh.\n")
    bounds = sampleMesh.GetBounds()
    #bounds = vadd(sampleMesh.GetBounds(), [-1, 1, -1, 1, -1, 1]) # pad the boundaries a little.
    print_info(VERB, "  Model bounds set to x=[%d,%d] y=[%d,%d] z=[%d,%d].\n"%tuple(bounds))
    print_info(VERB, "  Output resolution set to %dx%dx%d.\n"%tuple(resolution))
    voxeler = vtk.vtkVoxelModeller()
    voxeler.SetInput(sampleMesh)
    voxeler.SetModelBounds(bounds)#position in space to perform the voxelization
    #voxeler.SetModelBounds(sampleMesh.GetBounds())
    voxeler.SetSampleDimensions(resolution)
    #voxeler.SetScalarTypeToBit()
    #voxeler.SetScalarTypeToUnsignedChar()
    #voxeler.SetScalarTypeToChar()
    #voxeler.SetScalarType(VTK_CHAR)
    #voxeler.SetForegroundValue(1)
    #voxeler.SetBackgroundValue(0)
    #voxeler.SetMaximumDistance(10)
    voxeler.AddObserver("ProgressEvent", print_vtk_progress)
    voxeler.Update()
    print_info(VERB, "  Done.     \n")
    
    polyToStencilFilter = vtk.vtkPolyDataToImageStencil()
    polyToStencilFilter.SetInput(stripper.GetOutput())
    polyToStencilFilter.SetOutputWholeExtent(minX, maxX, minY, maxY, minZ, maxZ)
    polyToStencilFilter.SetOutputSpacing(1.0, 1.0, 1.0)
    polyToStencilFilter.SetOutputOrigin(0.0, 0.0, 0.0)
#polyToStencilFilter.SetInput(appendFilter.GetOutput())
    polyToStencilFilter.Update()
    print "vtkImageData."
    image = vtk.vtkImageData();
    image.SetSpacing(1.0, 1.0, 1.0);
    image.SetOrigin(0.0, 0.0, 0.0);
    image.SetExtent(minX, maxX, minY, maxY, minZ, maxZ);
#image.SetScalarTypeToUnsignedChar();
    image.SetScalarTypeToFloat();
    image.AllocateScalars();
    print "vtkImageStencil."
    stencil = vtk.vtkImageStencil()
    stencil.SetInput(image)
    stencil.SetStencil(polyToStencilFilter.GetOutput())
    stencil.ReverseStencilOn()
    stencil.SetBackgroundValue(255.0)
    stencil.Update()




#     imageCast = vtk.vtkImageCast()
#     imageCast.SetOutputScalarTypeToChar()
#     imageCast.SetInput(voxeler.GetOutput())

    shiftScale = vtk.vtkImageShiftScale()
    shiftScale.SetShift(0.0)
    shiftScale.SetScale(255.0)
    shiftScale.SetOutputScalarTypeToUnsignedChar()
    shiftScale.SetInputConnection(voxeler.GetOutputPort())

    print_info(VERB, "* Write voxel data to '"+out_file+"'.\n")
#     aWriter = vtk.vtkDataSetWriter()
#     aWriter.SetInputConnection(voxeler.GetOutputPort())
#     aWriter.SetFileName(out_file)

#     aWriter = vtk.vtkImageWriter()
#     aWriter.SetInputConnection(voxeler.GetOutputPort())
#     aWriter.SetFileDimensionality(3)
#     aWriter.SetFileName(out_file)

    aWriter = vtk.vtkTIFFWriter()#If () are missing the error reported is:
    ###ValueError: unbound method requires a vtkAlgorithm as the first argument
    #or
    ###ValueError: unbound method requires a vtkImageWriter as the first argument

    #aWriter.SetInputConnection(voxeler.GetOutputPort())
    aWriter.SetInputConnection(shiftScale.GetOutputPort())
    aWriter.SetFileDimensionality(3)
    aWriter.SetFileName(out_file + ".tif")
    #aWriter.SetCompressionToPackBits ()

#     aWriter = vtk.vtkMetaImageWriter()
#     aWriter.SetFileDimensionality(3)
#     aWriter.SetFileName(out_file)
#     aWriter.SetInputConnection(shiftScale.GetOutputPort())
#     #aWriter.SetInputConnection(imageCast.GetOutput())

#     aWriter = vtk.vtkPNGWriter()
#     aWriter.SetFileDimensionality(2)
#     #aWriter.SetFileName(out_file)
#     aWriter.SetFilePattern("VoxelModellerImage%04d.png")
#     aWriter.SetInputConnection(shiftScale.GetOutputPort())

    aWriter.AddObserver("ProgressEvent", print_vtk_progress)
    aWriter.Write()

    print_info(VERB, "  Done.\n")


main()
sys.exit(0)


