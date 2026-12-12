find_component_by_pattern("esp_emote_assets" EMOTE_ASSETS_COMPONENT EMOTE_ASSETS_PATH)
if(EMOTE_ASSETS_PATH)
    file(REMOVE_RECURSE "${ESP_VOCAT_ASSETS_STAGING}")
    file(REMOVE
        "${CMAKE_BINARY_DIR}/expression_assets.bin"
        "${CMAKE_BINARY_DIR}/expression_assets.bin.validated"
    )
    file(MAKE_DIRECTORY "${ESP_VOCAT_ASSETS_STAGING}/360_360")
    file(MAKE_DIRECTORY "${ESP_VOCAT_ASSETS_STAGING}/emoji_large")
    file(COPY "${EMOTE_ASSETS_PATH}/emoji_large/" DESTINATION "${ESP_VOCAT_ASSETS_STAGING}/emoji_large")
    file(COPY "${EMOTE_ASSETS_PATH}/360_360/layout.json" DESTINATION "${ESP_VOCAT_ASSETS_STAGING}/360_360")
    file(COPY "${CMAKE_CURRENT_SOURCE_DIR}/boards/espressif/esp-vocat/assets/360_360/emote.json"
         DESTINATION "${ESP_VOCAT_ASSETS_STAGING}/360_360")
    file(COPY "${CMAKE_CURRENT_SOURCE_DIR}/boards/espressif/esp-vocat/emoji/low_battery.eaf"
         DESTINATION "${ESP_VOCAT_ASSETS_STAGING}/emoji_large")
    file(COPY "${CMAKE_CURRENT_SOURCE_DIR}/boards/espressif/esp-vocat/emoji/battery_connected.eaf"
         DESTINATION "${ESP_VOCAT_ASSETS_STAGING}/emoji_large")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
        "${CMAKE_CURRENT_SOURCE_DIR}/boards/espressif/esp-vocat/assets/360_360/emote.json"
        "${CMAKE_CURRENT_SOURCE_DIR}/boards/espressif/esp-vocat/emoji/low_battery.eaf"
        "${CMAKE_CURRENT_SOURCE_DIR}/boards/espressif/esp-vocat/emoji/battery_connected.eaf"
    )
else()
    message(WARNING "esp_emote_assets component not found; ESP-VoCat custom emotes will be skipped")
endif()
