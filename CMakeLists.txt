cmake_minimum_required(VERSION 3.21)
project(dotkeep LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

find_package(Qt6 REQUIRED COMPONENTS Core Gui Network Qml Quick QuickControls2 DBus Test)

# Everything but main.cpp, shared by the app and the tests, so each source
# compiles once and a new file in src/ needs no line here.
file(GLOB dotkeep_sources CONFIGURE_DEPENDS src/*.cpp src/*.h)
list(REMOVE_ITEM dotkeep_sources ${CMAKE_SOURCE_DIR}/src/main.cpp)
add_library(dotkeep_core STATIC ${dotkeep_sources})
target_include_directories(dotkeep_core PUBLIC src)
target_link_libraries(dotkeep_core PUBLIC
  Qt6::Core Qt6::Gui Qt6::Network Qt6::Qml Qt6::Quick Qt6::QuickControls2 Qt6::DBus)
target_compile_options(dotkeep_core PUBLIC -Wall -Wextra)

add_executable(dotkeep src/main.cpp src/resources.qrc)
target_link_libraries(dotkeep PRIVATE dotkeep_core)

# The tests load the real Main.qml, so they carry the resources too.
enable_testing()
add_executable(dotkeep_tests tests/dotkeep_tests.cpp src/resources.qrc)
target_link_libraries(dotkeep_tests PRIVATE dotkeep_core Qt6::Test)
add_test(NAME dotkeep_tests COMMAND dotkeep_tests)
set_tests_properties(dotkeep_tests PROPERTIES ENVIRONMENT QT_QPA_PLATFORM=offscreen)

# `cmake --install build --prefix ~/.local` puts the app in the launcher
# before it is packaged; a package installs the same files under /usr.
include(GNUInstallDirs)
install(TARGETS dotkeep RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(FILES share/dotkeep.desktop DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)
install(FILES share/dotkeep.svg DESTINATION ${CMAKE_INSTALL_DATADIR}/icons/hicolor/scalable/apps)
install(FILES LICENSE DESTINATION ${CMAKE_INSTALL_DATADIR}/licenses/dotkeep)

add_test(NAME worker COMMAND /usr/bin/python3 ${CMAKE_SOURCE_DIR}/tests/test_worker.py)
install(PROGRAMS dotkeep.py DESTINATION ${CMAKE_INSTALL_DATADIR}/dotkeep)
install(FILES CMakeLists.txt README.md LICENSE .gitignore DESTINATION ${CMAKE_INSTALL_DATADIR}/dotkeep)
install(DIRECTORY src bin tests share DESTINATION ${CMAKE_INSTALL_DATADIR}/dotkeep USE_SOURCE_PERMISSIONS PATTERN "__pycache__" EXCLUDE)
