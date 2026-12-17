
import serial
import time

# Adapter le port selon le résultat de la commande précédente
arduino = serial.Serial('/dev/ttyUSB0', 9600, timeout=1)

time.sleep(2)

while True:
    angle = input("Angle du servo (0 à 30) : ")

    if angle.isdigit() and 0 <= int(angle) <= 30:
        arduino.write((angle + "\n").encode())
    else:
        print("Angle invalide")

