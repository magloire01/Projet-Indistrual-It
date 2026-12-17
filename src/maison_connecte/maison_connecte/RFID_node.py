
import rclpy
import time
import threading

from rclpy.node import Node
from std_msgs.msg import String
from pirc522 import RFID


class RFIDNode(Node):

    def __init__(self):
        super().__init__("rfid_node")

        # Initialisation du lecteur RFID
        self.rfid = RFID(pin_irq=None)

        # Liste des cles autorisees
        self.cles_autorisees = [
            "123-45-67-89",
            "234-56-78-90",
            "51-28-15-45-13",
        ]

        # PUBLISHER
        self.publisher_ = self.create_publisher(
            String,
            "/rfid/result",
            10
        )

        # SUBSCRIBER
        self.subscriber_ = self.create_subscription(
            String,
            "/rfid/result",
            self.callback_rfid,
            10
        )

        self.running = True

        # Thread de lecture du RFID
        self.rfid_thread = threading.Thread(
            target=self.read_rfid,
            daemon=True
        )

        self.rfid_thread.start()

        self.get_logger().info("RFID Node demarre !")
        self.get_logger().info("En attente d'un badge...")


    # ==================================
    # LECTURE DU BADGE RFID
    # ==================================

    def read_rfid(self):

        while self.running:

            try:

                error, tag_type = self.rfid.request()

                if not error:

                    (error, uid) = self.rfid.anticoll()

                    if not error:

                        # Conversion de l'UID
                        uid_str = "-".join(
                            str(x) for x in uid
                        )

                        # Verification de la cle
                        if uid_str in self.cles_autorisees:

                            resultat = "ACCES AUTORISE"

                        else:

                            resultat = "ACCES REFUSE"

                        # Creation du message ROS 2
                        msg = String()

                        msg.data = (
                            f"UID : {uid_str} | {resultat}"
                        )

                        # Publication
                        self.publisher_.publish(msg)

                        time.sleep(1)

            except Exception as error:

                if self.running:
                    self.get_logger().error(
                        f"Erreur RFID : {error}"
                    )

                time.sleep(1)


    # ==================================
    # CALLBACK DU SUBSCRIBER
    # ==================================

    def callback_rfid(self, msg):

        self.get_logger().info(
            f"BADGE DETECTE : {msg.data}"
        )


    # ==================================
    # FERMETURE
    # ==================================

    def close_rfid(self):

        self.running = False

        self.rfid.cleanup()


def main(args=None):

    rclpy.init(args=args)

    node = RFIDNode()

    try:

        rclpy.spin(node)

    except KeyboardInterrupt:

        pass

    finally:

        node.close_rfid()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
