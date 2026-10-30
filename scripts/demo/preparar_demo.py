"""Prepara la copia de pruebas campusgo_demo en la Raspberry, con datos anonimizados.

    ~/mi_proyecto_django/venv/bin/python scripts/demo/preparar_demo.py

1. Copia la estructura y los datos de la base real (campusgo) a campusgo_demo.
2. Anonimiza a los usuarios:
   - nombre "Estudiante <id>";
   - correo usuario<id>@demo.test;
   - sin dirección ni foto.
3. Les pone a todos una misma contraseña de prueba, guardada solo en ~/.campusgo_demo (permisos
   600). Se genera la primera vez y se reutiliza después.
4. Copia las imágenes de productos a ~/campusgo_demo_uploads, para que la copia no escriba en
   las de la página real.

La base real solo se lee. El script se niega a escribir en "campusgo".
Ver docs/PRUEBAS-DEMO.md.
"""
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

import bcrypt
import MySQLdb

REAL = 'campusgo'
DEMO = 'campusgo_demo'
USUARIO = 'campusgo_user'
CREDENCIAL = Path.home() / '.campusgo_demo'
UPLOADS_REALES = Path('/var/www/html/uploads')
UPLOADS_DEMO = Path.home() / 'campusgo_demo_uploads'


def clave_bd():
    """La contraseña de la BD sale de ~/.my.cnf (la misma que usan los respaldos)."""
    for linea in (Path.home() / '.my.cnf').read_text().splitlines():
        if linea.startswith('password='):
            return linea.split('=', 1)[1].strip()
    sys.exit('No encontré la contraseña de la base en ~/.my.cnf')


def clave_demo():
    if not CREDENCIAL.exists():
        CREDENCIAL.write_text(secrets.token_urlsafe(12) + '\n')
        CREDENCIAL.chmod(0o600)
    return CREDENCIAL.read_text().strip()


def main():
    assert DEMO != REAL
    clave = clave_bd()

    print(f'1/4 Copiando {REAL} → {DEMO}…')
    volcado = subprocess.run(
        ['mysqldump', '--single-transaction', '--no-tablespaces', REAL],
        check=True, capture_output=True,
    ).stdout
    subprocess.run(['mysql', '-u', USUARIO, f'-p{clave}', DEMO], input=volcado, check=True)

    print('2/4 Anonimizando usuarios…')
    conexion = MySQLdb.connect(user=USUARIO, passwd=clave, db=DEMO, charset='utf8mb4')
    cursor = conexion.cursor()
    cursor.execute('SELECT DATABASE()')
    if cursor.fetchone()[0] != DEMO:
        sys.exit('Conexión inesperada: no se modifica nada.')
    hash_demo = bcrypt.hashpw(clave_demo().encode(), bcrypt.gensalt()).decode()
    cursor.execute(
        "UPDATE usuarios SET nombre = CONCAT('Estudiante ', id), email = CONCAT('usuario', id, '@demo.test'), "
        "direccion = NULL, avatar = NULL, password = %s", [hash_demo])
    conexion.commit()
    print(f'    {cursor.rowcount} usuarios anonimizados')

    print('3/4 Copiando imágenes de productos…')
    if UPLOADS_DEMO.exists():
        shutil.rmtree(UPLOADS_DEMO)
    shutil.copytree(UPLOADS_REALES / 'productos', UPLOADS_DEMO / 'productos')
    (UPLOADS_DEMO / 'avatars').mkdir()

    print('4/4 Listo.')
    print(f'    Base: {DEMO} · imágenes: {UPLOADS_DEMO} · contraseña de prueba en {CREDENCIAL}')
    print('    Cuentas: usuario<id>@demo.test (ej. usuario21@demo.test)')


if __name__ == '__main__':
    main()
