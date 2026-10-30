#!/bin/bash
# Pone la Raspberry en la hora de Tijuana (estaba en la de Ciudad de México: una hora de más)
# y reinicia MariaDB para que tome la zona nueva. Las fechas guardadas no cambian: MariaDB
# guarda los TIMESTAMP en UTC y solo cambia cómo los muestra.
#
#   ssh -t admin@192.168.1.76 bash mi_proyecto_django/scripts/raspberry/zona_horaria_tijuana.sh
#
# Requiere la contraseña de sudo. La página se interrumpe un par de segundos mientras
# MariaDB se reinicia; Django se reconecta solo.
set -e

echo "Antes:   $(timedatectl show -p Timezone --value) · $(date '+%d %b %H:%M')"
sudo timedatectl set-timezone America/Tijuana
sudo systemctl restart mariadb
echo "Ahora:   $(timedatectl show -p Timezone --value) · $(date '+%d %b %H:%M')"
echo "LISTO-ZONA"
