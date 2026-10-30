#!/bin/bash
# Crea la base de pruebas campusgo_demo y da permisos a campusgo_user
# (también sobre test_campusgo, para poder correr las pruebas en la Raspberry).
echo "Se va a pedir la contraseña de sudo de la Raspberry (usuario admin)."
sudo mysql -e "CREATE DATABASE IF NOT EXISTS campusgo_demo CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
GRANT ALL PRIVILEGES ON campusgo_demo.* TO 'campusgo_user'@'localhost';
GRANT ALL PRIVILEGES ON test_campusgo.* TO 'campusgo_user'@'localhost';" && echo "LISTO-DEMO"
