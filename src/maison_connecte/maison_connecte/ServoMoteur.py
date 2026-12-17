
import serial
import time

arduino = serial.Serial('/dev/ttyACM0', 9600, timeout=1)

time.sleep(2)

try:
    while True:
        angle = input("Angle du servo (0 à 180) : ")

        if angle.isdigit() and 0 <= int(angle) <= 180:

            angle = int(angle)

            arduino.write(f"{angle}\n".encode())

            print("Commande envoyée :", angle)

        else:
            print("Angle invalide")

except KeyboardInterrupt:
    print("\nArrêt du programme.")

finally:
    arduino.close()
