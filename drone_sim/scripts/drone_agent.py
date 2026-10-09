#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import Int32
from nav_msgs.msg import Odometry
from rclpy.qos import QoSProfile, QoSReliabilityPolicy, QoSHistoryPolicy
import time

class DroneAgent(Node):
    def __init__(self):
        super().__init__('drone_agent')
        
        self.declare_parameter('drone_id', 0)
        self.drone_id = self.get_parameter('drone_id').value
        
        self.is_alive = True
        self.start_time = time.time()
        self.has_taken_off = False  # Track if the drone is airborne
        
        # Position Hold State Variables
        self.current_x = 0.0
        self.current_y = 0.0
        self.hover_target_x = None
        self.hover_target_y = None
        
        self.active_drones = {i: True for i in range(10)}
        self.last_heartbeats = {i: time.time() for i in range(10)}
        
        self.healing_end_time = 0.0
        self.healing_vel_y = 0.0
        self.mission_twist = Twist()
        
        # Publishers & Subscribers
        self.cmd_pub = self.create_publisher(Twist, f'/drone_{self.drone_id}/cmd_vel', 10)
        self.heartbeat_pub = self.create_publisher(Int32, '/swarm/heartbeats', 10)
        
        self.create_subscription(Twist, '/swarm_mission_cmd', self.mission_cmd_cb, 10)
        self.create_subscription(Int32, '/swarm/heartbeats', self.heartbeat_cb, 10)
        self.create_subscription(Int32, '/swarm/inject_fault', self.fault_cb, 10)
        
        # QoS Profile to match Gazebo's BEST_EFFORT sensor output
        qos_profile = QoSProfile(
            reliability=QoSReliabilityPolicy.BEST_EFFORT,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=10
        )
        
        # Odometry Subscriber with the QoS Profile applied
        self.create_subscription(Odometry, f'/drone_{self.drone_id}/odometry', self.odom_cb, qos_profile)
        
        self.create_timer(0.1, self.publish_heartbeat) 
        self.create_timer(0.05, self.control_loop)     
        
        self.get_logger().info(f"Drone Agent {self.drone_id} online with Position Hold (Best Effort QoS).")

    def mission_cmd_cb(self, msg):
        self.mission_twist = msg
        
    def heartbeat_cb(self, msg):
        sender_id = msg.data
        self.last_heartbeats[sender_id] = time.time()
        self.active_drones[sender_id] = True
        
    def fault_cb(self, msg):
        if msg.data == self.drone_id:
            self.is_alive = False
            self.get_logger().warn(f"Drone {self.drone_id} FAILED! Dropping out of swarm.")
            
    def odom_cb(self, msg):
        # Continuously update the drone's actual physical coordinates
        self.current_x = msg.pose.pose.position.x
        self.current_y = msg.pose.pose.position.y
            
    def publish_heartbeat(self):
        if self.is_alive:
            msg = Int32()
            msg.data = self.drone_id
            self.heartbeat_pub.publish(msg)
            
    def control_loop(self):
        current_time = time.time()
        
        # SCENARIO A: Drone is dead
        if not self.is_alive:
            fail_twist = Twist()
            fail_twist.linear.z = -2.0 
            self.cmd_pub.publish(fail_twist)
            return
            
        # Network Grace Period
        if current_time - self.start_time > 5.0:
            for i in range(10):
                if i != self.drone_id and self.active_drones[i]:
                    if current_time - self.last_heartbeats[i] > 0.5:
                        self.active_drones[i] = False
                        self.get_logger().info(f"Drone {self.drone_id} detected that Drone {i} failed!")
                        self.calculate_reconfiguration(i)
                    
        # Check if the pilot is actively pushing keys OR if the drone is healing itself
        is_moving = (self.mission_twist.linear.x != 0.0 or 
                     self.mission_twist.linear.y != 0.0 or 
                     self.mission_twist.linear.z != 0.0 or 
                     self.mission_twist.angular.z != 0.0)
                     
        is_healing = (current_time < self.healing_end_time)
        
        # Arm the drone if an ascend command is given
        if self.mission_twist.linear.z > 0.0:
            self.has_taken_off = True
        
        final_twist = Twist()
        
        if is_moving or is_healing:
            # We are actively flying. Clear the hover lock.
            self.hover_target_x = None
            self.hover_target_y = None
            
            final_twist.linear.x = self.mission_twist.linear.x
            final_twist.linear.z = self.mission_twist.linear.z
            final_twist.angular.z = self.mission_twist.angular.z
            
            if is_healing:
                final_twist.linear.y = self.mission_twist.linear.y + self.healing_vel_y
            else:
                final_twist.linear.y = self.mission_twist.linear.y
        else:
            # NO commands given. 
            if not self.has_taken_off:
                # Do nothing while resting on the ground to prevent flipping
                final_twist.linear.x = 0.0
                final_twist.linear.y = 0.0
                final_twist.linear.z = 0.0
                final_twist.angular.z = 0.0
            else:
                # We are airborne and idle. Engage Position Hold against the wind!
                if self.hover_target_x is None:
                    self.hover_target_x = self.current_x
                    self.hover_target_y = self.current_y
                    self.get_logger().info(f"Drone {self.drone_id} locking position: X:{self.current_x:.2f} Y:{self.current_y:.2f}")
                    
                # Proportional (P) Controller to actively fight the wind drift
                pos_kp = 1.2 
                final_twist.linear.x = (self.hover_target_x - self.current_x) * pos_kp
                final_twist.linear.y = (self.hover_target_y - self.current_y) * pos_kp
                final_twist.linear.z = 0.0 
                final_twist.angular.z = 0.0
            
        self.cmd_pub.publish(final_twist)
        
    def calculate_reconfiguration(self, dead_id):
        """ Dynamic Energy-Aware Decentralized Logic """
        left_count = sum(1 for i in range(0, dead_id) if self.active_drones[i])
        right_count = sum(1 for i in range(dead_id + 1, 10) if self.active_drones[i])
        
        # In a real drone, this would be estimated via onboard sensors or IMU drift. 
        # For simulation, this parameter matches your Gazebo wind. Change to -5.0 to test reverse wind.
        estimated_wind_y = -5.0 
        
        base_move_cost = 10.0
        wind_multiplier = 1.4 # Aerodynamic impact factor
        
        # Vector Directions for the healing maneuvers
        dir_left_moves = 1.0   # Left group slides toward +Y (Right)
        dir_right_moves = -1.0 # Right group slides toward -Y (Left)
        
        # Calculate Total Swarm Energy Cost dynamically using Vector Math:
        # Cost = Base - (Movement_Direction * Wind_Direction * Multiplier)
        cost_left_moves = left_count * (base_move_cost - (dir_left_moves * estimated_wind_y * wind_multiplier))
        cost_right_moves = right_count * (base_move_cost - (dir_right_moves * estimated_wind_y * wind_multiplier))
        
        # Execute the mathematically cheapest maneuver
        if cost_left_moves <= cost_right_moves:
            if self.drone_id < dead_id:
                self.healing_vel_y = 1.0 # Slide Right
                self.healing_end_time = time.time() + 3.0
                self.get_logger().info(f"Drone {self.drone_id} shifting RIGHT. Est Cost: {cost_left_moves:.1f} vs {cost_right_moves:.1f}")
        else:
            if self.drone_id > dead_id:
                self.healing_vel_y = -1.0 # Slide Left
                self.healing_end_time = time.time() + 3.0
                self.get_logger().info(f"Drone {self.drone_id} shifting LEFT. Est Cost: {cost_right_moves:.1f} vs {cost_left_moves:.1f}")

def main(args=None):
    rclpy.init(args=args)
    agent = DroneAgent()
    rclpy.spin(agent)
    agent.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()