import shutil
import tempfile
from datetime import datetime
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings

from proyectof.management.commands.cargar_compras import COMPRADORES
from recomendador.experto import inferir
from recomendador.hechos import historial

MEDIA_TEMPORAL = tempfile.mkdtemp()


def contar(consulta, parametros=None):
    with connection.cursor() as cursor:
        cursor.execute(consulta, parametros or [])
        return cursor.fetchone()[0]


def usuario(clave):
    with connection.cursor() as cursor:
        cursor.execute('SELECT id FROM usuarios WHERE email = %s', [COMPRADORES[clave]['email']])
        return cursor.fetchone()[0]


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL)
class ComprasSimuladasTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        claves = str(Path(tempfile.mkdtemp()) / 'claves')
        call_command('cargar_catalogo', claves=claves, stdout=StringIO())
        call_command('cargar_compras', claves=claves, stdout=StringIO())
        cls.claves = claves

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_TEMPORAL, ignore_errors=True)
        super().tearDownClass()

    def diagnosticos(self, clave):
        return {regla for regla, _ in inferir(usuario(clave)).diagnosticos}

    def test_crea_compradores_compras_y_favoritos(self):
        self.assertEqual(contar("SELECT COUNT(*) FROM usuarios WHERE rol = 'comprador'"), 5)
        self.assertEqual(contar('SELECT COUNT(*) FROM compra_realizada'), 29)
        self.assertEqual(contar('SELECT COUNT(*) FROM ventas'), 29)
        self.assertEqual(contar('SELECT COUNT(*) FROM favoritos'), 4)

    def test_correrlo_dos_veces_no_duplica(self):
        call_command('cargar_compras', claves=self.claves, stdout=StringIO())
        self.assertEqual(contar('SELECT COUNT(*) FROM compra_realizada'), 29)
        self.assertEqual(contar('SELECT COUNT(*) FROM favoritos'), 4)

    def test_no_descuenta_inventario(self):
        self.assertEqual(contar('SELECT COUNT(*) FROM productos WHERE activo = 1'), 100)

    def test_sistemas_es_frecuente_de_tecnologia(self):
        inferencia = inferir(usuario('sistemas'))
        self.assertEqual(inferencia.memoria.perfil.dominante.categoria, 'tecnologia')
        self.assertTrue({'R03', 'R04', 'R07'} <= self.diagnosticos('sistemas'))

    def test_cafeteria_tiene_consumo_recurrente(self):
        inferencia = inferir(usuario('cafeteria'))
        self.assertEqual(inferencia.memoria.perfil.dominante.categoria, 'comida')
        self.assertIn('R08', self.diagnosticos('cafeteria'))

    def test_variado_recibe_un_complemento_comprado_junto(self):
        recomendaciones = inferir(usuario('variado'), maximo=20).recomendaciones
        complementos = [r.nombre for r in recomendaciones if 'R13' in r.reglas]
        self.assertIn('Multímetro digital', complementos)

    def test_primer_semestre_tiene_historial_corto(self):
        self.assertIn('R06', self.diagnosticos('primersemestre'))

    def test_nuevo_ingreso_arranca_en_frio_con_lo_mas_comprado(self):
        inferencia = inferir(usuario('nuevoingreso'))
        self.assertIn('R05', {r for r, _ in inferencia.diagnosticos})
        self.assertTrue(inferencia.recomendaciones)
        self.assertTrue(all('R15' in r.reglas for r in inferencia.recomendaciones))

    def test_r21_no_recomienda_lo_que_ya_compro_salvo_consumo(self):
        for clave in COMPRADORES:
            comprados = {c.nombre for c in historial(usuario(clave))}
            for r in inferir(usuario(clave), maximo=50).recomendaciones:
                if r.nombre in comprados:
                    self.assertIn(r.categoria, ('comida', 'servicios'), f'{clave}: {r.nombre}')

    def test_r22_los_perfiles_con_varias_categorias_reciben_variedad(self):
        for clave in ('sistemas', 'cafeteria', 'variado'):
            recomendaciones = inferir(usuario(clave)).recomendaciones
            self.assertGreaterEqual(len({r.categoria for r in recomendaciones}), 2, clave)
            self.assertLessEqual(max(sum(1 for r in recomendaciones if r.categoria == c)
                                     for c in {r.categoria for r in recomendaciones}), 3, clave)

    def test_r23_la_cafeteria_recibe_lo_que_compra_a_esa_hora(self):
        manana = inferir(usuario('cafeteria'), ahora=datetime(2026, 11, 26, 8))
        mediodia = inferir(usuario('cafeteria'), ahora=datetime(2026, 11, 26, 13))
        tarde = inferir(usuario('cafeteria'), ahora=datetime(2026, 11, 26, 17))
        self.assertEqual(manana.recomendaciones[0].nombre, 'Café americano')
        self.assertIn('R23', manana.recomendaciones[0].reglas)
        self.assertEqual(mediodia.recomendaciones[0].nombre, 'Burrito de asada')
        self.assertIn('R23', mediodia.recomendaciones[0].reglas)
        self.assertNotIn('R23', {r for rec in tarde.recomendaciones for r in rec.reglas})

    def test_r24_el_carrito_cambia_la_recomendacion(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT nombre, id FROM productos WHERE nombre IN ('Kit Arduino Uno para principiantes', "
                           "'Multímetro digital')")
            ids = dict(cursor.fetchall())
        kit, multimetro = ids['Kit Arduino Uno para principiantes'], ids['Multímetro digital']
        nuevo = usuario('nuevoingreso')
        sin_carrito = inferir(nuevo, maximo=10)
        con_carrito = inferir(nuevo, maximo=10, carrito=frozenset({kit}))
        self.assertNotIn(multimetro, [r.producto_id for r in sin_carrito.recomendaciones])
        rec = next(r for r in con_carrito.recomendaciones if r.producto_id == multimetro)
        self.assertIn('R24', rec.reglas)
        self.assertIn('Va con Kit Arduino Uno para principiantes, que tienes en tu carrito', rec.razones)
        self.assertNotIn(kit, [r.producto_id for r in con_carrito.recomendaciones])  # R25

    def test_todos_reciben_recomendaciones(self):
        for clave in COMPRADORES:
            self.assertTrue(inferir(usuario(clave)).recomendaciones, clave)
