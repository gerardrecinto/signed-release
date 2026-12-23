cmake_minimum_required(VERSION 3.20)
file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/VERSION" FRAMECHECK_VERSION LIMIT_COUNT 1)
project(framecheck VERSION ${FRAMECHECK_VERSION} LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_library(framecheck src/frame.cpp)
target_include_directories(framecheck PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>)

add_executable(frametool src/frametool.cpp)
target_link_libraries(frametool PRIVATE framecheck)

if(MSVC)
  target_compile_options(framecheck PRIVATE /W4 /WX)
else()
  target_compile_options(framecheck PRIVATE -Wall -Wextra -Werror)
endif()

include(CTest)
if(BUILD_TESTING)
  add_executable(frame_test tests/frame_test.cpp)
  target_link_libraries(frame_test PRIVATE framecheck)
  add_test(NAME vectors COMMAND frame_test ${CMAKE_CURRENT_SOURCE_DIR}/tests/vectors.txt)
endif()

install(TARGETS framecheck frametool)
install(DIRECTORY include/ DESTINATION include)
