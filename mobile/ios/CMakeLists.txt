cmake_minimum_required(VERSION 3.24)
project(Haeon LANGUAGES CXX OBJCXX)
add_executable(Haeon MACOSX_BUNDLE main.mm runtime.cpp geometry.cpp animation.cpp matching.cpp replica.cpp
    world.cpp stream.cpp model.cpp physics.cpp virtual.cpp)
set_target_properties(Haeon PROPERTIES
    MACOSX_BUNDLE_INFO_PLIST "${CMAKE_CURRENT_SOURCE_DIR}/Info.plist"
    XCODE_ATTRIBUTE_PRODUCT_BUNDLE_IDENTIFIER "__BUNDLE__"
    XCODE_ATTRIBUTE_TARGETED_DEVICE_FAMILY "1,2"
    XCODE_ATTRIBUTE_CLANG_ENABLE_OBJC_ARC YES
    XCODE_GENERATE_SCHEME YES CXX_STANDARD 20 OBJCXX_STANDARD 20
    XCODE_ATTRIBUTE_CLANG_CXX_LANGUAGE_STANDARD "c++20")
target_link_libraries(Haeon PRIVATE "-framework UIKit" "-framework Foundation"
    "-framework GLKit" "-framework OpenGLES" "-framework AVFoundation")

add_custom_command(TARGET Haeon POST_BUILD
    COMMAND "${CMAKE_COMMAND}" -E copy_directory
        "${CMAKE_CURRENT_SOURCE_DIR}/game" "$<TARGET_BUNDLE_DIR:Haeon>/game"
    VERBATIM)
