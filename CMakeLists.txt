cmake_minimum_required(VERSION 3.10)

project(Aether VERSION 1.2.1)

set(CMAKE_MODULE_PATH "${CMAKE_SOURCE_DIR}/cmake")

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED OFF)
set(CMAKE_CXX_EXTENSIONS OFF)

if (CMAKE_SYSTEM_NAME STREQUAL "Darwin")
	include_directories(SYSTEM /usr/local/include)
	set(UI_TYPE "CocoaUI")
elseif (CMAKE_SYSTEM_NAME STREQUAL "Linux")
	set(UI_TYPE "X11UI")
elseif (CMAKE_SYSTEM_NAME STREQUAL "Windows")
	add_compile_definitions(NOMINMAX WIN32_LEAN_AND_MEAN)
	set(UI_TYPE "WindowsUI")
else()
	message(FATAL_ERROR "Unrecognized Platform!")
endif()


include_directories(SYSTEM extern/lv2)


add_subdirectory(src/DSP)

option(BUILD_GUI "Build user interface" ON)
# Build the GUI for OpenGL 3.1 / GLSL 1.40 instead of 3.3 / 1.50. Needed on
# drivers that stop at 3.1 -- the Raspberry Pi's V3D among them, where the
# default build fails at runtime with "GLSL 1.50 is not supported" and then
# "failed to create a NanoVG context", so no window ever appears.
option(GUI_GL31 "Target OpenGL 3.1 / GLSL 1.40 in the GUI (Raspberry Pi V3D)" OFF)

if (BUILD_GUI)
	add_subdirectory(src/UI)
endif()


# create Aether.lv2
# The fonts are only read by the native GUI, so a bundle built without it
# (e.g. for the Zynthian, which draws its own control pages) does not need them.
if (BUILD_GUI)
	add_custom_target(copy_fonts ALL
		COMMAND ${CMAKE_COMMAND} -E copy_directory ${CMAKE_SOURCE_DIR}/resources/fonts aether.lv2/fonts)
endif()

add_custom_target(copy_dsp_binaries ALL
	${CMAKE_COMMAND} -E copy "$<TARGET_FILE:aether_dsp>" aether.lv2/
	DEPENDS aether_dsp
)

if (BUILD_GUI)
	add_custom_target(copy_ui_binaries ALL
		${CMAKE_COMMAND} -E copy "$<TARGET_FILE:aether_ui>" aether.lv2/
		DEPENDS aether_ui
	)
endif()

# Web GUI for MOD hosts (mod-ui, MOD Dwarf, pi-Stomp). Independent of the
# native X11/Cocoa/Windows UI above: hosts that cannot show a web GUI keep
# using the native one, and mod-ui uses this instead of ignoring the plugin.
option(BUILD_MODGUI "Install the MOD web GUI into the bundle" ON)

if (BUILD_MODGUI)
	set(MODGUI_SEEALSO ", <modgui.ttl>")
	set(MODGUI_FILES
		aether.html
		aether.css
		aether.js
		screenshot-aether.png
		thumbnail-aether.png
	)
	foreach(modgui_file ${MODGUI_FILES})
		configure_file(
			"${CMAKE_SOURCE_DIR}/resources/modgui/${modgui_file}"
			"aether.lv2/modgui/${modgui_file}"
			COPYONLY
		)
	endforeach()
	configure_file(resources/modgui.ttl aether.lv2/modgui.ttl COPYONLY)
else()
	set(MODGUI_SEEALSO "")
endif()

# The native UI is only advertised when it is actually built, otherwise the
# bundle would declare a ui:${UI_TYPE} whose binary is not there. Hosts that
# render their own control pages (Zynthian) then see a plugin with no UI at all.
if (BUILD_GUI)
	configure_file(resources/ui.ttl.in ui.ttl.part @ONLY)
	file(READ "${CMAKE_CURRENT_BINARY_DIR}/ui.ttl.part" UI_BLOCK)
	set(UI_UI_DECL "\tui:ui <http://github.com/Dougal-s/Aether#ui>;\n")
else()
	set(UI_BLOCK "")
	set(UI_UI_DECL "")
endif()

# Factory presets. Each is a plain control-port preset, so hosts can load them
# and save their own without the plugin needing any state support.
option(BUILD_PRESETS "Install the factory presets into the bundle" ON)

if (BUILD_PRESETS)
	file(GLOB PRESET_FILES "${CMAKE_SOURCE_DIR}/resources/presets/*.ttl")
	if (NOT PRESET_FILES)
		message(FATAL_ERROR
			"BUILD_PRESETS is on but resources/presets is empty; "
			"run python3 tools/gen_presets.py")
	endif()
	foreach(preset_file ${PRESET_FILES})
		get_filename_component(preset_name "${preset_file}" NAME)
		configure_file("${preset_file}" "aether.lv2/presets/${preset_name}" COPYONLY)
	endforeach()
	file(READ "${CMAKE_SOURCE_DIR}/resources/presets.ttl" PRESET_MANIFEST)
else()
	set(PRESET_MANIFEST "")
endif()

configure_file(resources/manifest.ttl.in aether.lv2/manifest.ttl)
configure_file(resources/aether.ttl.in aether.lv2/aether.ttl)


# Tests
option(BUILD_TESTS "Build tests" OFF)

if (BUILD_TESTS)
	set(BUILD_GMOCK OFF CACHE BOOL "Builds the googlemock subproject")
	set(INSTALL_GTEST OFF CACHE BOOL "Enable installation of googletest. (Projects embedding googletest may want to turn this OFF.)")
	add_subdirectory("${CMAKE_SOURCE_DIR}/extern/googletest")

	enable_testing()
	add_subdirectory(tests/tests)
endif()

option(BUILD_BENCHMARKS "Build benchmarks" OFF)

if (BUILD_BENCHMARKS)
	set(BENCHMARK_ENABLE_LTO OFF CACHE BOOL "Enable link time optimisation of the benchmark library.")
	set(BENCHMARK_ENABLE_TESTING OFF CACHE BOOL "Enable testing of the benchmark library.")
	add_subdirectory("${CMAKE_SOURCE_DIR}/extern/benchmark")

	enable_testing()
	add_subdirectory(tests/benchmarks)
endif()
