cmake_minimum_required(VERSION 3.8)
project(drone_sim)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# find dependencies
find_package(ament_cmake REQUIRED)
find_package(rclpy REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(std_msgs REQUIRED)

# Install launch files and worlds
install(DIRECTORY
  launch
  worlds
  DESTINATION share/${PROJECT_NAME}
)

# Install Python executable scripts
install(PROGRAMS
  scripts/drone_teleop_keyboard.py
  scripts/generate_swarm_world.py
  scripts/fault_injector.py
  scripts/drone_agent.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()