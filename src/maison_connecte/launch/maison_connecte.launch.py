"""Lance les capteurs de la maison connectée + l'interface web (interface_web.py).

Utilisation :
    ros2 launch maison_connecte maison_connecte.launch.py
Options :
    web:=false             ne lance pas l'interface web
    port:=8080             port de l'interface web
    lcd:=true              lance aussi l'écran LCD (EcranLCD)
    web_file:=/chemin/interface_web.py   (détecté automatiquement sinon)

L'interface est ensuite accessible sur http://<ip-du-raspberry>:8080
"""

import os
import sys
from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _find_web_file() -> str:
    """Cherche interface_web.py en remontant depuis ce fichier (racine du projet)."""
    env = os.environ.get("MAISON_WEB_FILE")
    if env:
        return env
    here = Path(__file__)
    for start in (here.absolute(), here.resolve()):  # chemin install/ et chemin source
        for parent in start.parents:
            f = parent / "interface_web.py"
            if f.is_file():
                return str(f)
    return "interface_web.py"


def generate_launch_description():
    args = [
        DeclareLaunchArgument("web", default_value="true", description="Lancer l'interface web"),
        DeclareLaunchArgument("port", default_value="8080", description="Port de l'interface web"),
        DeclareLaunchArgument("lcd", default_value="false", description="Lancer l'ecran LCD"),
        DeclareLaunchArgument("web_file", default_value=_find_web_file(), description="Chemin de interface_web.py"),
    ]

    capteurs = [
        Node(package="maison_connecte", executable="Capteur_Temperature", name="temperature_node", output="screen"),
        Node(package="maison_connecte", executable="Detecteur_Fumee", name="Detecteur_fumee", output="screen"),
        Node(package="maison_connecte", executable="RFID", name="rfid_node", output="screen"),
        Node(package="maison_connecte", executable="EcranLCD", name="lcd_node", output="screen",
             condition=IfCondition(LaunchConfiguration("lcd"))),
    ]

    web = ExecuteProcess(
        cmd=[sys.executable or "python3", LaunchConfiguration("web_file"), "--port", LaunchConfiguration("port")],
        output="screen",
        condition=IfCondition(LaunchConfiguration("web")),
    )

    return LaunchDescription(args + capteurs + [web])
