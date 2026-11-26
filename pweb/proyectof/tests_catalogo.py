import os
import tempfile
from collections import Counter
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.db import connection
from django.test import TestCase

from proyectof.management.commands.cargar_catalogo import VENDEDORES, leer_catalogo
from recomendador.hechos import es_nombre_de_prueba


def contar(consulta, parametros=None):
    with connection.cursor() as cursor:
        cursor.execute(consulta, parametros or [])
        return cursor.fetchone()[0]


class CatalogoSimuladoTests(TestCase):

    def setUp(self):
        carpeta = tempfile.mkdtemp()
        self.claves = Path(carpeta) / 'claves'

    def cargar(self):
        call_command('cargar_catalogo', claves=str(self.claves), stdout=StringIO())

    def test_el_csv_tiene_100_productos_repartidos(self):
        productos = leer_catalogo()
        self.assertEqual(len(productos), 100)
        self.assertEqual(Counter(p['vendedor'] for p in productos), {'A': 50, 'B': 50})
        self.assertEqual(
            {p['categoria'] for p in productos},
            {'tecnologia', 'libros', 'comida', 'ropa', 'servicios', 'otros'},
        )

    def test_ningun_nombre_parece_de_prueba(self):
        sospechosos = [p['nombre'] for p in leer_catalogo() if es_nombre_de_prueba(p['nombre'])]
        self.assertEqual(sospechosos, [])

    def test_no_hay_nombres_repetidos_por_vendedor(self):
        claves = Counter((p['vendedor'], p['nombre']) for p in leer_catalogo())
        self.assertEqual([c for c, n in claves.items() if n > 1], [])

    def test_carga_vendedores_y_productos_activos(self):
        self.cargar()
        correos = [v['email'] for v in VENDEDORES.values()]
        self.assertEqual(contar(
            "SELECT COUNT(*) FROM usuarios WHERE rol = 'vendedor' AND email IN (%s, %s)", correos), 2)
        self.assertEqual(contar(
            "SELECT COUNT(*) FROM productos p JOIN usuarios u ON u.id = p.vendedor_id "
            "WHERE u.email IN (%s, %s) AND p.activo = 1 AND p.estado = 'disponible'", correos), 100)

    def test_correrlo_dos_veces_no_duplica(self):
        self.cargar()
        self.cargar()
        self.assertEqual(contar("SELECT COUNT(*) FROM productos"), 100)
        self.assertEqual(contar("SELECT COUNT(*) FROM usuarios"), 2)

    def test_las_contrasenas_no_se_imprimen_y_se_guardan_aparte(self):
        salida = StringIO()
        call_command('cargar_catalogo', claves=str(self.claves), stdout=salida)
        lineas = self.claves.read_text(encoding='utf-8').split()
        self.assertEqual(len(lineas), 4)  # correo y contraseña de cada vendedor
        for password in lineas[1::2]:
            self.assertNotIn(password, salida.getvalue())
        if os.name == 'posix':
            self.assertEqual(self.claves.stat().st_mode & 0o777, 0o600)
