cmake_minimum_required(VERSION 3.20)

project(SHIELD_Satellite_Damage_Recognition_and_Assessment_Engine
    VERSION 0.1.0
    LANGUAGES CXX
)

add_executable(shield_cpp main.cpp)
target_compile_features(shield_cpp PRIVATE cxx_std_17)
target_compile_definitions(shield_cpp PRIVATE SHIELD_VERSION="${PROJECT_VERSION}")

if(MSVC)
    target_compile_options(shield_cpp PRIVATE /W4 /permissive-)
else()
    target_compile_options(shield_cpp PRIVATE -Wall -Wextra -Wpedantic)
endif()
