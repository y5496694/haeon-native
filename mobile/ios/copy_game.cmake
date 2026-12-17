# Resolve the actual bundle during the Xcode build, including archive and
# CONFIGURATION_BUILD_DIR overrides. Copy resources before Xcode signs the app.
if("$ENV{TARGET_BUILD_DIR}" STREQUAL "" OR "$ENV{UNLOCALIZED_RESOURCES_FOLDER_PATH}" STREQUAL "")
    message(FATAL_ERROR "Missing Xcode product or resource directory")
endif()
set(resources "$ENV{TARGET_BUILD_DIR}/$ENV{UNLOCALIZED_RESOURCES_FOLDER_PATH}")
file(COPY "${CMAKE_CURRENT_LIST_DIR}/game" DESTINATION "${resources}")
