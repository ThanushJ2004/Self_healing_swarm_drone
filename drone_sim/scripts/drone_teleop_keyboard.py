#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
import sys
import termios
import tty
import select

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
            # Wait up to 0.1 seconds for the FIRST character.
            rlist, _, _ = select.select([sys.stdin], [], [], 0.1)
            
            if rlist:
                key = sys.stdin.read(1)
                if key == '\x1b':
                    key += sys.stdin.read(2) # Arrow keys
            else:
                key = ''
                
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)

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

            twist = Twist()
            twist.linear.x = float(target_linear_vel_x)
            twist.linear.y = float(target_linear_vel_y)
            twist.linear.z = float(target_linear_vel_z)
            twist.angular.x = 0.0
            twist.angular.y = 0.0
            twist.angular.z = float(target_angular_vel_z)
            
            for pub in publishers_list:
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
