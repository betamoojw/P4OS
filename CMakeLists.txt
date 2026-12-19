cmake_minimum_required(VERSION 3.16)

# P4OS firmware for Waveshare LCD-5 and LCD-X (7/8/10.1); see docs/BOARDS.md.
#
# Only what main needs is built: the components imported from AmoledOS that
# are not wired to the P4 yet (the web portal, the dynamic loader) wait in
# components/ until their phase (docs/plan/PLAN.md).
set(COMPONENTS main)

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
include(${CMAKE_CURRENT_LIST_DIR}/cmake/board.cmake)

# Before project(): the fonts' definitions go into every component's flags.
include(${CMAKE_CURRENT_LIST_DIR}/components/aos_fonts/aos_fonts.cmake)

# The firmware version comes from `git describe --tags` at build time, via
# the app descriptor (aos_hal_firmware_version); not pinned here, as on the
# watch.
project(p4os)

# Offline Chinese glyphs occupy the previously unused storage partition.
# Included in a full serial flash; application OTA preserves this resource.
configure_file("${CMAKE_CURRENT_LIST_DIR}/assets/cjk/cjk.bin" "${CMAKE_BINARY_DIR}/cjk.bin" COPYONLY)
esptool_py_flash_to_partition(flash "storage" "${CMAKE_BINARY_DIR}/cjk.bin")

# TinyUSB's endpoint buffers in PSRAM (components/aos_hal/tusb/aos_tusb_config.h
# says why and how): every library that compiles TinyUSB's headers takes that
# configuration file instead of esp_tinyusb's, which it includes. The managed
# components stay untouched.
idf_build_get_property(build_components BUILD_COMPONENTS)
set(AOS_TUSB_DIR ${CMAKE_CURRENT_LIST_DIR}/components/aos_hal/tusb)
foreach(c espressif__tinyusb espressif__esp_tinyusb aos_hal)
    if(c IN_LIST build_components)
        idf_component_get_property(lib ${c} COMPONENT_LIB)
        target_include_directories(${lib} PRIVATE ${AOS_TUSB_DIR})
        target_compile_definitions(${lib} PRIVATE "CFG_TUSB_CONFIG_FILE=\"aos_tusb_config.h\"")
    endif()
endforeach()

# Keep the timing-sensitive C6 link at -O2. The four offline languages and
# web catalogues need the rest of the firmware built for size to fit both
# 0x7F0000 OTA slots. Use -D "P4OS_KEEP_O2=..." to benchmark another list.
# A flag added here comes after the build's own, so it is the one that
# counts.
if(NOT DEFINED P4OS_KEEP_O2)
    set(P4OS_KEEP_O2 espressif__esp_hosted espressif__esp_wifi_remote)
endif()
# Every library a component's directory builds, its subdirectories' too:
# esp_hosted's component is only an INTERFACE over a dozen of its own.
function(p4os_keep_o2 dir)
    get_property(targets DIRECTORY ${dir} PROPERTY BUILDSYSTEM_TARGETS)
    foreach(t ${targets})
        get_target_property(type ${t} TYPE)
        if(type STREQUAL "STATIC_LIBRARY" OR type STREQUAL "OBJECT_LIBRARY")
            target_compile_options(${t} PRIVATE -O2)
        endif()
    endforeach()
    get_property(subdirs DIRECTORY ${dir} PROPERTY SUBDIRECTORIES)
    foreach(d ${subdirs})
        p4os_keep_o2(${d})
    endforeach()
endfunction()
foreach(c ${P4OS_KEEP_O2})
    if(c IN_LIST build_components)
        idf_component_get_property(dir ${c} COMPONENT_DIR)
        p4os_keep_o2(${dir})
    endif()
endforeach()
