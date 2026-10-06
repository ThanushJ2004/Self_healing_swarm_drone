#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
import sys
import termios
import tty
import select
import time

settings = termios.tcgetattr(sys.stdin)

msg = """
Control Your Swarm!
---------------------------
Moving around:
        w
   a    s    d

Altitude:
   Up     : Ascend
   Down   : Descend

Yaw:
   q    : Rotate Left
   e    : Rotate Right

Fault Injection & Naive Self-Heal:
   Press 0-9  : Fail drone (Will drop, swarm will auto-heal)

CTRL-C to quit
"""

move_bindings = {
    'w': (1,0,0,0),
    's': (-1,0,0,0),
    'a': (0,1,0,0),
    'd': (0,-1,0,0),
    '\x1b[A': (0,0,1,0),  
    '\x1b[B': (0,0,-1,0), 
    'q': (0,0,0,1),
    'e': (0,0,0,-1),
}

def main(args=None):
    rclpy.init(args=args)
    node = rclpy.create_node('drone_teleop_keyboard')
    
    publishers_list = []
    for i in range(10):
        pub = node.create_publisher(Twist, f'/drone_{i}/cmd_vel', 10)
        publishers_list.append(pub)
        
    # Track which drones are active vs. failed
    active_drones = {i: True for i in range(10)}
    
    # Healing state variables
    healing_end_time = 0.0
    healing_drones = []
    healing_vel_y = 0.0
    
    speed = 1.0
    turn = 0.4

    print(msg)
    
    target_linear_vel_x = 0.0
    target_linear_vel_y = 0.0
    target_linear_vel_z = 0.0
    target_angular_vel_z = 0.0

    try:
        while rclpy.ok():
            tty.setraw(sys.stdin.fileno())
            rlist, _, _ = select.select([sys.stdin], [], [], 0.1)
            
            if rlist:
                key = sys.stdin.read(1)
                if key == '\x1b':
                    key += sys.stdin.read(2)
            else:
                key = ''
                
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)

            # Check for fault injection keys (0-9)
            if key in [str(i) for i in range(10)]:
                drone_id = int(key)
                if active_drones[drone_id]: # Only trigger if not already failed
                    active_drones[drone_id] = False
                    print(f"\r\n[Fault] Drone {drone_id} FAILED! Dropping to ground.")
                    
                    # Naive Algorithm: Count which side has fewer drones
                    left_count = drone_id
                    right_count = 9 - drone_id
                    
                    if left_count <= right_count:
                        # Left side has fewer (or equal) drones. They must slide Right (+Y)
                        healing_drones = list(range(0, drone_id))
                        healing_vel_y = 1.0
                        print(f"\r[Naive Heal] Left side has fewer drones ({left_count}). Shifting right!")
                    else:
                        # Right side has fewer drones. They must slide Left (-Y)
                        healing_drones = list(range(drone_id + 1, 10))
                        healing_vel_y = -1.0
                        print(f"\r[Naive Heal] Right side has fewer drones ({right_count}). Shifting left!")
                        
                    # Drones are 3m apart. Moving at 1m/s takes 3 seconds to close the gap.
                    healing_end_time = time.time() + 3.0
                continue
                
            if key in move_bindings.keys():
                target_linear_vel_x = move_bindings[key][0] * speed
                target_linear_vel_y = move_bindings[key][1] * speed
                target_linear_vel_z = move_bindings[key][2] * speed
                target_angular_vel_z = move_bindings[key][3] * turn
            elif key == '' or key == ' ' or key == 'k':
                target_linear_vel_x = 0.0
                target_linear_vel_y = 0.0
                target_linear_vel_z = 0.0
                target_angular_vel_z = 0.0
            else:
                if key == '\x03': # CTRL-C
                    break

            # Base twist from keyboard teleop
            twist = Twist()
            twist.linear.x = float(target_linear_vel_x)
            twist.linear.y = float(target_linear_vel_y)
            twist.linear.z = float(target_linear_vel_z)
            twist.angular.x = 0.0
            twist.angular.y = 0.0
            twist.angular.z = float(target_angular_vel_z)
            
            # Descend command for failed drones
            fail_twist = Twist()
            fail_twist.linear.z = -2.0 
            
            current_time = time.time()
            
            for i, pub in enumerate(publishers_list):
                if not active_drones[i]:
                    pub.publish(fail_twist)
                elif i in healing_drones and current_time < healing_end_time:
                    # Apply automated healing slide while maintaining forward/upward keyboard inputs
                    heal_twist = Twist()
                    heal_twist.linear.x = twist.linear.x
                    heal_twist.linear.y = twist.linear.y + healing_vel_y
                    heal_twist.linear.z = twist.linear.z
                    heal_twist.angular.z = twist.angular.z
                    pub.publish(heal_twist)
                else:
                    pub.publish(twist)
            
            rclpy.spin_once(node, timeout_sec=0)
            
    except Exception as e:
        print(e)
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()