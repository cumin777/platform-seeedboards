cmake_minimum_required(VERSION 3.16)
list(APPEND EXTRA_COMPONENT_DIRS
    "$ENV{SEEED_PLATFORM_DIR}/components/seeed_uf2"
    "$ENV{SEEED_PLATFORM_DIR}/components/xiao_esp32_s31_bsp")
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(uf2_uart_command)
