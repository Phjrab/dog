cmake_minimum_required(VERSION 3.20)
option(E1_PICO "Build RP2040 Raspberry Pi Pico firmware" OFF)
if(E1_PICO)
    set(PICO_BOARD pico CACHE STRING "Original Raspberry Pi Pico")
    include("$ENV{PICO_SDK_PATH}/external/pico_sdk_import.cmake")
endif()
project(maltese_e1 LANGUAGES C CXX ASM)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(E1_PICO)
    if(NOT PICO_BOARD STREQUAL "pico")
        message(FATAL_ERROR "E1 targets the original Raspberry Pi Pico only")
    endif()
    pico_sdk_init()
    if(NOT TARGET pico_stdio_usb)
        message(FATAL_ERROR "Pico SDK requires its TinyUSB dependency")
    endif()
    add_executable(e1_pico pico_main.cpp)
    target_link_libraries(e1_pico PRIVATE pico_stdlib pico_stdio_usb hardware_pwm hardware_watchdog hardware_clocks)
    pico_enable_stdio_usb(e1_pico 1)
    pico_enable_stdio_uart(e1_pico 0)
    # Use SDK descriptors, but perform all USB traffic explicitly in the main loop.
    target_compile_definitions(e1_pico PRIVATE
        PICO_STDIO_USB_ENABLE_IRQ_BACKGROUND_TASK=0
        PICO_STDIO_USB_ENABLE_TINYUSB_INIT=1
        PICO_STDIO_USB_CONNECTION_WITHOUT_DTR=0
        PICO_STDIO_USB_CONNECT_WAIT_TIMEOUT_MS=0
        PICO_STDIO_USB_DEFAULT_CRLF=0
        PICO_ENABLE_USB_RESET_VIA_BAUD_RATE=0
        PICO_ENABLE_USB_RESET_VIA_VENDOR_INTERFACE=0
        PICO_STDIO_USB_STDOUT_TIMEOUT_US=0
    )
    pico_add_extra_outputs(e1_pico)
else()
    enable_testing()
    add_executable(e1_host host.cpp)
    add_executable(e1_tests test_control.cpp)
    add_test(NAME e1_control COMMAND e1_tests)
endif()
