
#!/usr/bin/env python3
import rclpy
import board
import adafruit_dht

from rclpy.node import Node
from sensor_msgs.msg import Temperature


class TemperatureNode(Node):

    def __init__(self):
        super().__init__("temperature_node")

        # 1. Configuration du capteur
        # Choisir DHT11 ou DHT22 selon ton modèle
        SENSOR_MODEL = "DHT11"

        if SENSOR_MODEL == "DHT11":
            self.sensor = adafruit_dht.DHT11(
                board.D4,
                use_pulseio=False
            )
        else:
            self.sensor = adafruit_dht.DHT22(
                board.D4,
                use_pulseio=False
            )

        # 2. Creation du Publisher
        self.publisher_ = self.create_publisher(
            Temperature,
            "temperature",
            10
        )

        # 3. Creation du Subscriber
        self.subscriber_ = self.create_subscription(
            Temperature,
            "temperature",
            self.callback_temperature,
            10
        )

        # 4. Timer : lecture toutes les 2 secondes
        self.timer = self.create_timer(
            2.0,
            self.publish_temperature
        )

        self.get_logger().info(
            "Temperature Node demarre !"
        )

    # --------------------------
    # PUBLISHER
    # --------------------------
    def publish_temperature(self):

        try:
            # Recuperer la temperature
            temp = self.sensor.temperature

            # Creer le message ROS2
            msg = Temperature()

            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = "temperature_sensor"
            msg.temperature = float(temp)
            msg.variance = 0.0

            # Publier la temperature
            self.publisher_.publish(msg)

            self.get_logger().info(
                f"Temperature publiee : {temp} °C"
            )

        except RuntimeError as error:
            # Certaines lectures du DHT peuvent echouer
            self.get_logger().warning(
                f"Erreur lecture capteur : {error}"
            )

    # --------------------------
    # SUBSCRIBER
    # --------------------------
    def callback_temperature(self, msg):

        temperature = msg.temperature

        self.get_logger().info(
            f"Temperature recue : {temperature:.1f} °C"
        )

        if temperature > 30.0:
            self.get_logger().warning(
                "Temperature elevee !"
            )

def main(args=None):

    rclpy.init(args=args)

    node = TemperatureNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.sensor.exit()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
