# V0.3 research slice: robot observation interoperability
The existing simulation-only kernel remains unchanged. Offline fixtures normalize ROS 2 JointState and LeRobot scalar motor observations into immutable samples. No network connection, authentication, real actuator access or safety certification is implemented. Receipt timestamps must come from a trusted local monotonic clock; sequence scope is one source/body stream per process. Restart requires a new trusted stream binding. ObservationWindow is a local projection, not an authority for execution.

## Upstream candidates
- https://github.com/huggingface/lerobot : robot abstraction, datasets, policy training; offline scalar fixture adapter in this slice.
- https://github.com/ros-controls/ros2_control : controller lifecycle and driver separation; future gateway.
- https://github.com/google-deepmind/mujoco : physics simulation; future simulation adapter.
- https://github.com/espressif/esp-idf : MCU firmware; future authenticated telemetry.
- https://github.com/78/xiaozhi-esp32 : voice terminal and MCP; existing offline catalog.
No upstream source copied. Preserve existing MIT license; review pinned upstream licenses and hardware assets before reuse.
Next: authenticated stream epochs, bounded queues, schema conformance against pinned upstream versions, simulator integration, hardware-in-loop validation. Never feed unverified samples directly into the action kernel.
