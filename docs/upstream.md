# Upstream research map
No upstream code copied or vendored. Verify licenses and pin commits before importing any source.
| Project | Observed architectural pattern | Planned LAAP application |
|---|---|---|
| [Agnes Harness](https://github.com/AgnesAI-Labs/agnes-harness/blob/main/docs/develop/architecture.md) | Kernel owns authorization/recovery, plugin generations, unknown effects | Journal and explicit reconciliation |
| [XiaoZhi ESP32](https://github.com/78/xiaozhi-esp32/blob/main/docs/mcp-protocol.md) | Device as MCP server, gateway as MCP client | Adapter behind Hardware SDK; no direct actuator tools |
| [ros2_control](https://github.com/ros-controls/ros2_control) | Controller/driver separation | Hardware abstraction and controller lifecycle |
| [micro-ROS](https://github.com/micro-ROS/micro_ros_espidf_component) | ESP-IDF component for ROS integration | MCU observation adapter candidate |
| [Zenoh Pico](https://github.com/eclipse-zenoh/zenoh-pico) | Embedded data transport | Candidate for observation transport evaluation |
Agnes/ros2_control Apache-2.0; XiaoZhi MIT. Review every dependency and asset separately. No claim of compatibility until conformance tests exist.
