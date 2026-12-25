idf_component_register(SRCS main.c box2tri_r8.S INCLUDE_DIRS "." "../../protocol"
    PRIV_REQUIRES esp_wifi esp_phy esp_event nvs_flash esp_timer esp_driver_gpio esp_hw_support esp_rom hal soc heap)
target_compile_options(${COMPONENT_LIB} PRIVATE $<$<COMPILE_LANGUAGE:C>:-O2;-Wall;-Wextra;-Wshadow;-fno-jump-tables;-fno-tree-loop-distribute-patterns>)
# The PHY library starts every calibration tone in this one function. main.c counts the calls and refuses them after start-up.
target_link_options(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=ram_start_tx_tone_step" "-T${CMAKE_CURRENT_LIST_DIR}/ring_guard.ld")
