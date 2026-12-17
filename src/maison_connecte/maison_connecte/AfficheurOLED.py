
import rclpy

from rclpy.node import Node
from sensor_msgs.msg import Temperature
from std_msgs.msg import Bool, String

from RPLCD.i2c import CharLCD


class LCDNode(Node):

    def __init__(self):
        super().__init__("lcd_node")

        # INITIALISATION DE L'ECRAN
        self.lcd = CharLCD(
            i2c_expander='PCF8574',
            address=0x27,
            port=1,
            cols=16,
            rows=2,
            dotsize=8
        )

        self.lcd.clear()

        self.temperature = None
        self.smoke = None

        # SUBSCRIBER TEMPERATURE
        self.temperature_subscriber = self.create_subscription(
            Temperature,
            "/temperature",
            self.callback_temperature,
            10
        )

        # SUBSCRIBER FUMEE
        self.smoke_subscriber = self.create_subscription(
            Bool,
            "/TopicDetFum",
            self.callback_smoke,
            10
        )

        # PUBLISHER
        self.publisher_ = self.create_publisher(
            String,
            "/display/status",
            10
        )

        # MESSAGE INITIAL
        self.affichage("MAISON CONNECTEE", "Initialisation")

        self.get_logger().info("LCD Node demarre !")


    # CALLBACK TEMPERATURE
    def callback_temperature(self, msg):

        self.temperature = msg.temperature

        self.update_display()


    # CALLBACK FUMEE
    def callback_smoke(self, msg):

        self.smoke = msg.data

        self.update_display()


    # FONCTION AFFICHAGE
    def affichage(self, ligne1, ligne2):

        self.lcd.clear()

        self.lcd.cursor_pos = (0, 0)
        self.lcd.write_string(ligne1[:16].ljust(16))

        self.lcd.cursor_pos = (1, 0)
        self.lcd.write_string(ligne2[:16].ljust(16))


    # MISE A JOUR DES DONNEES
    def update_display(self):

        if self.temperature is None:
            temp_text = "Temp: attente"
        else:
            temp_text = f"Temp: {self.temperature:.1f} C"

        if self.smoke is None:
            smoke_text = "Fumee: attente"
        elif self.smoke:
            smoke_text = "FUMEE DETECTEE"
        else:
            smoke_text = "Fumee: aucune"

        # AFFICHAGE SUR LCD
        self.affichage(temp_text, smoke_text)

        # PUBLICATION DE L'ETAT
        msg = String()
        msg.data = temp_text + " | " + smoke_text

        self.publisher_.publish(msg)

        self.get_logger().info(msg.data)


    # FERMETURE DE L'ECRAN
    def close_lcd(self):

        self.lcd.close(clear=True)


def main(args=None):

    rclpy.init(args=args)

    node = LCDNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.close_lcd()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
