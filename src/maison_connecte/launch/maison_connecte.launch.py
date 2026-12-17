"""Lance les capteurs de la maison connectée + l'IHM web (Next_factorys/ihm).

Utilisation :
    ros2 launch maison_connecte maison_connecte.launch.py
Options :
    ihm:=false            ne lance pas l'interface web
    lcd:=true             lance aussi l'écran LCD (EcranLCD)
    ihm_dir:=/chemin/ihm  dossier contenant app.py (détecté automatiquement sinon)
    python:=python3       interpréteur utilisé pour l'IHM (doit voir rclpy + flask)

L'IHM est ensuite accessible sur http://<ip-du-raspberry>:5000
"""

import os
import sys
from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, LogInfo
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _find_ihm_dir() -> str:
    """Cherche Next_factorys/ihm/app.py en remontant depuis ce fichier."""
    env = os.environ.get("NEXT_FACTORY_IHM")
    if env:
        return env
    here = Path(__file__)
    candidates = [here.absolute(), here.resolve()]  # chemin install/ et chemin source (symlink-install)
    for start in candidates:
        for parent in start.parents:
            ihm = parent / "Next_factorys" / "ihm"
            if (ihm / "app.py").is_file():
                return str(ihm)
    return ""


def generate_launch_description():
    default_ihm = _find_ihm_dir()

    ihm_arg = DeclareLaunchArgument("ihm", default_value="true", description="Lancer l'IHM web")
    lcd_arg = DeclareLaunchArgument("lcd", default_value="false", description="Lancer l'ecran LCD")
    ihm_dir_arg = DeclareLaunchArgument(
        "ihm_dir", default_value=default_ihm, description="Dossier de l'IHM (contient app.py)"
    )
    python_arg = DeclareLaunchArgument(
        "python", default_value=sys.executable or "python3", description="Interpreteur Python de l'IHM"
    )

    temperature = Node(
        package="maison_connecte",
        executable="Capteur_Temperature",
        name="temperature_node",
        output="screen",
    )

    fumee = Node(
        package="maison_connecte",
        executable="Detecteur_Fumee",
        name="Detecteur_fumee",
        output="screen",
    )

    rfid = Node(
        package="maison_connecte",
        executable="RFID",
        name="rfid_node",
        output="screen",
    )

    lcd = Node(
        package="maison_connecte",
        executable="EcranLCD",
        name="lcd_node",
        output="screen",
        condition=IfCondition(LaunchConfiguration("lcd")),
    )

    ihm = ExecuteProcess(
        cmd=[LaunchConfiguration("python"), "app.py"],
        cwd=LaunchConfiguration("ihm_dir"),
        output="screen",
        condition=IfCondition(LaunchConfiguration("ihm")),
    )

    return LaunchDescription([
        ihm_arg,
        lcd_arg,
        ihm_dir_arg,
        python_arg,
        LogInfo(msg=["IHM : ", LaunchConfiguration("ihm_dir"), " -> http://<ip>:5000"]),
        temperature,
        fumee,
        rfid,
        lcd,
        ihm,
    ])
