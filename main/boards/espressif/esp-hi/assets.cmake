# Pin AAF assets to a fixed image_player commit so builds stay reproducible.
# Only pack AAF files referenced by emoji_display.cc — the full test_8bit set
# plus wakenet models overflows the 1MB assets partition on the 4MB ESP-HI
# flash map (see #2228).
set(URL "https://github.com/espressif2022/image_player/raw/d61e0ccb1d7b0a2a214d0c90f5451fd683f41682/test_apps/test_8bit")
set(EMOJI_DIR "${CMAKE_BINARY_DIR}/emoji")
file(MAKE_DIRECTORY ${EMOJI_DIR})

set(FILES_TO_DOWNLOAD
    "Anger_loop.aaf"
    "asking.aaf"
    "blink_quick.aaf"
    "connecting.aaf"
    "happy_loop.aaf"
    "panic_loop.aaf"
    "sad_loop.aaf"
    "scorn_loop.aaf"
    "wake.aaf"
)

# Drop leftover AAF files from previous full-set downloads so they are not packed.
file(GLOB EXISTING_AAF "${EMOJI_DIR}/*.aaf")
foreach(EXISTING IN LISTS EXISTING_AAF)
    get_filename_component(EXISTING_NAME "${EXISTING}" NAME)
    list(FIND FILES_TO_DOWNLOAD "${EXISTING_NAME}" _aaf_idx)
    if(_aaf_idx EQUAL -1)
        file(REMOVE "${EXISTING}")
        message(STATUS "Removed unused ESP-HI emoji asset ${EXISTING_NAME}")
    endif()
endforeach()

foreach(FILENAME IN LISTS FILES_TO_DOWNLOAD)
    set(REMOTE_FILE "${URL}/${FILENAME}")
    set(LOCAL_FILE "${EMOJI_DIR}/${FILENAME}")

    # Check if local file exists
    if(EXISTS ${LOCAL_FILE})
        message(STATUS "File ${FILENAME} already exists, skipping download")
    else()
        message(STATUS "Downloading ${FILENAME}")
        file(DOWNLOAD ${REMOTE_FILE} ${LOCAL_FILE}
             STATUS DOWNLOAD_STATUS)
        list(GET DOWNLOAD_STATUS 0 STATUS_CODE)
        if(NOT STATUS_CODE EQUAL 0)
            message(FATAL_ERROR "Failed to download ${FILENAME} from ${URL}")
        endif()
    endif()
endforeach()
