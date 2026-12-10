"""
Sistema experto - 3er parcial.
Encadenamiento hacia adelante, hacia atrás e interfaz de voz.

Uso:
    python sistema_experto.py                       # teclado
    python sistema_experto.py --voz                 # micrófono + respuestas habladas
    python sistema_experto.py --archivo demo_base.txt --voz
"""
import argparse
import re
import unicodedata

from encadenamiento import BaseConocimiento
from voz import Voz

AYUDA = """Comandos (escritos o dictados):
  regla <si ... entonces ...>     agrega una regla     ej: regla si llueve entonces hay trafico
  hecho <afirmación>              agrega un hecho      ej: hecho no hay trafico
  adelante                        encadenamiento hacia adelante (deduce todo)
  pregunta <meta>                 encadenamiento hacia atrás  ej: pregunta voy a trabajar
  consistencia                    revisa la base con el árbol semántico del 2do parcial
  mostrar                         lista átomos, reglas y hechos
  limpiar                         borra la base
  ayuda / salir
Sin prefijo: lo que tenga «si ... entonces» se toma como regla; lo que termine en «?» como pregunta;
el resto como hecho."""


def sin_acentos(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def mostrar(voz, lineas, resumen=None):
    for l in lineas:
        print(l)
    if resumen:
        voz.hablar(resumen)


def procesar(kb, voz, texto):
    """Devuelve False si hay que salir."""
    t = texto.strip()
    if not t:
        return True
    cmd = sin_acentos(t.lower())
    primera, _, resto = t.partition(" ")
    clave = sin_acentos(primera.lower()).strip(",:")

    if clave in ("salir", "terminar", "adios"):
        voz.hablar("Hasta luego.")
        return False
    if clave in ("ayuda",):
        print(AYUDA)
        return True
    if clave in ("adelante", "deduce", "deducir") or cmd.startswith("encadenamiento adelante"):
        mostrar(voz, *kb.reporte_adelante())
        return True
    if clave in ("mostrar", "listar", "base"):
        mostrar(voz, kb.listar())
        return True
    if clave == "limpiar":
        kb.__init__()
        voz.hablar("Base de conocimiento borrada.")
        return True
    if clave == "consistencia":
        if not kb.formulas:
            voz.hablar("La base está vacía.")
            return True
        ok, n = kb.consistencia()
        voz.hablar(f"La base es consistente, con {n} {'mundo posible' if n == 1 else 'mundos posibles'}." if ok
                   else "La base es inconsistente: todas las ramas del árbol se cierran.")
        return True

    if clave in ("regla", "hecho", "pregunta", "atras") and resto.strip():
        accion, contenido = clave, resto.strip()
    elif cmd.startswith("encadenamiento atras ") or cmd.startswith("hacia atras "):
        accion, contenido = "pregunta", t.split(" ", 2)[2]
    elif t.endswith("?") or t.startswith("¿"):
        accion, contenido = "pregunta", t
    elif kb.es_regla(t):
        accion, contenido = "regla", t
    else:
        accion, contenido = "hecho", t

    if accion == "pregunta" or accion == "atras":
        meta = kb.parsear_meta(contenido)
        if not meta:
            voz.hablar("No conozco ese concepto. Primero agrégalo en una regla o un hecho.")
            return True
        mostrar(voz, *kb.reporte_atras(meta))
    else:
        tipo, msg = kb.agregar(contenido) if accion == "hecho" else kb.agregar_regla(contenido)
        print(msg)
        voz.hablar("Regla agregada." if tipo == "regla" else
                   "Hecho agregado." if tipo == "hecho" else "No pude entender esa oración.")
    return True


def main():
    ap = argparse.ArgumentParser(description="Sistema experto: encadenamientos + voz")
    ap.add_argument("--archivo", help="cargar base desde archivo de texto (una oración por línea)")
    ap.add_argument("--voz", action="store_true", help="usar micrófono y respuestas habladas")
    ap.add_argument("--solo-habla", action="store_true", help="responder en voz pero escribir comandos")
    args = ap.parse_args()

    voz = Voz(usar_microfono=args.voz, usar_voz=args.voz or args.solo_habla)
    kb = BaseConocimiento()
    print("=" * 60)
    print(" SISTEMA EXPERTO - 3er PARCIAL (adelante / atrás / voz)")
    print("=" * 60)

    if args.archivo:
        for m in kb.cargar_archivo(args.archivo):
            print(" ", m)
        voz.hablar(f"Cargué {len(kb.reglas)} reglas y {len(kb.hechos)} hechos.")
    print(AYUDA)

    seguir = True
    while seguir:
        try:
            seguir = procesar(kb, voz, voz.escuchar("\n> "))
        except (EOFError, KeyboardInterrupt):
            break
        except Exception as e:  # que un error no tire la sesión
            print(f"[ERROR] {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
