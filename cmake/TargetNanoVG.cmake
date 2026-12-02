set(NANOVG_SOURCE_DIR "${CMAKE_SOURCE_DIR}/extern/nanovg/src")

add_library(nanovg STATIC "${NANOVG_SOURCE_DIR}/nanovg.c")

target_compile_definitions(nanovg
	PUBLIC NANOVG_GL3_IMPLEMENTATION
	PRIVATE WIN32_LEAN_AND_MEAN _CRT_SECURE_NO_WARNINGS
)

# GL31: NanoVG's GL3 backend hardcodes "#version 150 core" in its shaders,
# which drivers capped at GLSL 1.40 reject outright -- on the Raspberry Pi's
# V3D the GUI dies with "GLSL 1.50 is not supported" and then "failed to
# create a NanoVG context", so no window appears at all.
#
# Nothing in those shaders actually needs 1.50: they use in/out, texture() and
# a std140 uniform block, all of which 1.40 has. So compile the backend
# against a copy of the header with just that line changed, kept in the build
# tree, rather than switching to the GL2 backend (which needs GL_LUMINANCE and
# GL_GENERATE_MIPMAP, absent from our core-profile glad loader) or carrying a
# patch against the submodule.
if (GUI_GL31)
	set(NANOVG_GL31_DIR "${CMAKE_BINARY_DIR}/nanovg-gl31")
	set(NANOVG_GL_HEADER "${NANOVG_SOURCE_DIR}/nanovg_gl.h")

	file(READ "${NANOVG_GL_HEADER}" NANOVG_GL_SOURCE)
	string(FIND "${NANOVG_GL_SOURCE}" "#version 150 core" NANOVG_GL31_FOUND)
	if (NANOVG_GL31_FOUND EQUAL -1)
		message(FATAL_ERROR
			"GUI_GL31: '#version 150 core' not found in ${NANOVG_GL_HEADER}. "
			"NanoVG has changed; check which GLSL version its GL3 backend now emits.")
	endif()
	string(REPLACE "#version 150 core" "#version 140" NANOVG_GL_SOURCE "${NANOVG_GL_SOURCE}")
	file(WRITE "${NANOVG_GL31_DIR}/nanovg_gl.h" "${NANOVG_GL_SOURCE}")

	# Re-run cmake if the submodule's header changes under us.
	set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${NANOVG_GL_HEADER}")

	# Ahead of the submodule's own directory, so #include <nanovg_gl.h> in
	# ui_tree.cpp picks up the patched copy.
	target_include_directories(nanovg SYSTEM BEFORE PUBLIC "${NANOVG_GL31_DIR}")
endif()

set(OpenGL_GL_PREFERENCE GLVND)
find_package(OpenGL REQUIRED)
target_link_libraries(nanovg OpenGL::GL)

target_include_directories(nanovg SYSTEM PUBLIC "${NANOVG_SOURCE_DIR}")

set_target_properties(nanovg PROPERTIES
	POSITION_INDEPENDENT_CODE ON
	C_VISIBILITY_PRESET hidden
)
