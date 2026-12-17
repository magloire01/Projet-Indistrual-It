#! /usr/bin/env python3
import rclpy
from rclpy.node import Node

from std_msgs.msg import Bool
from gpiozero import DigitalInputDevice

class Detecteur_Fumee_Publisher(Node):
    def __init__(self):
        super().__init__("Detecteur_fumee")
        self.sensor = DigitalInputDevice(14, pull_up=None, active_state=False)
        self.detPub_ = self.create_publisher(Bool, "TopicDetFum",10)

        self.detSub_ = self.create_subscription(Bool, "TopicDetFum",self.callBack_funSub,10)

        self.timer_ = self.create_timer(0.5, self.publish_smoke)
        self.get_logger().info("publisher du detecteur de fumee demarrer")

    def publish_smoke(self):
        fumee = self.sensor.is_active
        msg=Bool()
        msg.data = fumee
        self.detPub_.publish(msg)
        self.get_logger().info("fumee detectee " + str(fumee))

    def callBack_funSub(self, msg):
        if msg.data:
            self.get_logger().warn("Fumee Detectee")
        else:
            self.get_logger().info("Aucune fumee Detectee")


def main(args=None):
    rclpy.init(args=args)
    node = Detecteur_Fumee_Publisher()
    rclpy.spin(node)

    node.sensor.close()
    node.destroy_node()
    rclpy.shutdown()

if __name__ == "___main__" :
    main()