#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32
import sys
import termios
import tty
import select

settings = termios.tcgetattr(sys.stdin)

msg = """
Swarm Fault Injector
---------------------------
Press 0-9 to broadcast a failure command to Drone 0-9.

CTRL-C to quit
"""

def main(args=None):
    rclpy.init(args=args)
    node = rclpy.create_node('fault_injector')
    fault_pub = node.create_publisher(Int32, '/swarm/inject_fault', 10)
    
    print(msg)
    
    try:
        while rclpy.ok():
            tty.setraw(sys.stdin.fileno())
            rlist, _, _ = select.select([sys.stdin], [], [], 0.1)
            
            if rlist:
                key = sys.stdin.read(1)
            else:
                key = ''
                
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)

            if key in [str(i) for i in range(10)]:
                drone_id = int(key)
                fault_msg = Int32()
                fault_msg.data = drone_id
                fault_pub.publish(fault_msg)
                print(f"\r\n[Fault Injector] Broadcasted failure command for Drone {drone_id}.")
            elif key == '\x03': # CTRL-C
                break
                
            rclpy.spin_once(node, timeout_sec=0)
            
    except Exception as e:
        print(e)
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()