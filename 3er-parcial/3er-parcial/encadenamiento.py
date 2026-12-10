"""
Encadenamiento hacia adelante y hacia atrás sobre la base de conocimiento.

Reutiliza el TokenizadorSistemasExpertos y el AnalizadorFormulas del 2do parcial
(El_Token_V5_1.py) para traducir español -> lógica proposicional, y sobre esas
fórmulas construye reglas tipo Horn extendidas:

    antecedente  = conjunción de literales (las disyunciones se expanden en
                   varias reglas alternativas)
    consecuente  = conjunción de literales
    literal      = átomo ("p") o átomo negado ("¬p")
"""
import difflib
import re

from El_Token_V5_1 import (
    TokenizadorSistemasExpertos,
    AnalizadorFormulas,
    MotorInferencia,
    NodoArbolSemantico,
)

LETRAS_EXTRA = list("abcdfghijklmn")  # amplía las 11 letras originales (p..z)


def neg(lit):
    """Complemento de un literal: p <-> ¬p."""
    return lit[1:] if lit.startswith("¬") else "¬" + lit


class Regla:
    def __init__(self, id_, antecedente, consecuente, texto):
        self.id = id_
        self.ant = antecedente      # lista de literales (conjunción)
        self.cons = consecuente     # lista de literales (conjunción)
        self.texto = texto          # oración original


class BaseConocimiento:
    def __init__(self):
        self.tok = TokenizadorSistemasExpertos()
        self.tok.letras_disponibles.extend(LETRAS_EXTRA)
        self.an = AnalizadorFormulas()
        self.reglas = []            # lista de Regla
        self.hechos = {}            # literal -> texto original (orden de inserción)
        self.formulas = []          # todas las fórmulas, para el árbol semántico
        self.avisos = []
        self._n_reglas = 0

    # ------------------------------------------------------------------ utilidades
    def frase(self, letra):
        for f, l in self.tok.tabla_atomos.items():
            if l == letra:
                return f
        return letra

    def es(self, lit):
        """'p es V' / 'p es F'"""
        return f"{lit[1:]} es F" if lit.startswith("¬") else f"{lit} es V"

    def asig(self, lit):
        """'p = V' / 'p = F'"""
        return f"{lit[1:]} = F" if lit.startswith("¬") else f"{lit} = V"

    def con_frase(self, texto_lit, lit):
        base = lit[1:] if lit.startswith("¬") else lit
        return f"{texto_lit} («{self.frase(base)}»)"

    def es_f(self, lit):
        return self.con_frase(self.es(lit), lit)

    def asig_f(self, lit):
        return self.con_frase(self.asig(lit), lit)

    # ------------------------------------------------------------------ análisis de fórmulas
    def _literales_conj(self, f):
        """Si f es conjunción de literales devuelve la lista; si no, None."""
        tipo, izq, der = self.an.encontrar_conector_principal(f)
        if tipo == "ATOMO":
            return [izq] if len(izq) == 1 and izq.isalpha() else None
        if tipo == "ATOMO_NEGADO":
            return ["¬" + izq]
        if tipo == "CONJUNCION":
            a, b = self._literales_conj(izq), self._literales_conj(der)
            return a + b if a is not None and b is not None else None
        return None

    def _alternativas(self, f):
        """Forma normal disyuntiva sencilla: lista de conjunciones de literales."""
        tipo, izq, der = self.an.encontrar_conector_principal(f)
        if tipo == "ATOMO":
            return [[izq]] if len(izq) == 1 and izq.isalpha() else None
        if tipo == "ATOMO_NEGADO":
            return [["¬" + izq]]
        if tipo == "DISJUNCION":
            a, b = self._alternativas(izq), self._alternativas(der)
            return a + b if a is not None and b is not None else None
        if tipo == "CONJUNCION":
            a, b = self._alternativas(izq), self._alternativas(der)
            if a is None or b is None:
                return None
            return [x + y for x in a for y in b]
        return None

    # ------------------------------------------------------------------ alta de conocimiento
    @staticmethod
    def es_regla(texto):
        t = texto.lower().strip()
        return " entonces " in f" {t} " or t.startswith("si ") or "si y solo si" in t

    def agregar(self, texto):
        """Clasifica la oración (regla o hecho) y la agrega. Devuelve (tipo, mensaje)."""
        texto = texto.strip()
        texto = re.sub(r"^(R|H)\d+\s*:\s*", "", texto, flags=re.I)  # "R1: ..."
        if not texto:
            return "vacio", "Oración vacía."
        if self.es_regla(texto):
            return self.agregar_regla(texto)
        return self.agregar_hecho(texto)

    def agregar_hecho(self, texto):
        self.tok.registrar_atomos_de_base([texto])
        formula = self.tok.traducir_oracion(texto)
        lits = self._literales_conj(formula) if formula else None
        if not lits:
            msg = f"No pude interpretar «{texto}» como un hecho (átomos o conjunción de átomos)."
            self.avisos.append(msg)
            return "error", msg
        for l in lits:
            self.hechos.setdefault(l, texto)
        self.formulas.append(formula)
        return "hecho", f"Hecho agregado: {formula}  ({', '.join(self.asig(l) for l in lits)})"

    def agregar_regla(self, texto):
        self.tok.registrar_atomos_de_base([texto])
        formula = self.tok.traducir_oracion(texto)
        self._n_reglas += 1
        n = self._n_reglas
        pares = []   # (ant_str, cons_str, sufijo)
        tipo, izq, der = self.an.encontrar_conector_principal(formula) if formula else ("", "", "")
        if tipo == "CONDICIONAL":
            pares.append((izq, der, ""))
        elif tipo == "BICONDICIONAL":
            pares.append((izq, der, "a"))
            pares.append((der, izq, "b"))
        else:
            self._n_reglas -= 1
            msg = f"«{texto}» no tiene forma «si ... entonces ...» reconocible (fórmula: {formula or 'vacía'})."
            self.avisos.append(msg)
            return "error", msg

        creadas = []
        for ant_s, cons_s, suf in pares:
            alts = self._alternativas(ant_s)
            cons = self._literales_conj(cons_s)
            if alts is None or cons is None:
                self.avisos.append(f"R{n}{suf}: no es una regla de tipo Horn (consecuente con ∨ o fórmulas anidadas); se ignora.")
                continue
            for k, ant in enumerate(alts, 1):
                id_ = f"R{n}{suf}" + (f".{k}" if len(alts) > 1 else "")
                self.reglas.append(Regla(id_, ant, cons, texto))
                creadas.append(id_)
        if not creadas:
            return "error", self.avisos[-1]
        self.formulas.append(formula)
        return "regla", f"Regla {', '.join(creadas)} agregada: {formula}"

    def cargar_archivo(self, ruta):
        mensajes = []
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if linea and not linea.startswith("#"):
                    mensajes.append(self.agregar(linea)[1])
        return mensajes

    # ------------------------------------------------------------------ ENCADENAMIENTO HACIA ADELANTE
    def encadenar_adelante(self):
        """Dispara reglas hasta el punto fijo. Devuelve dict con log, conocidos, etc."""
        conocidos = dict(self.hechos)          # literal -> quién lo produjo
        log = []
        disparadas = []
        pendientes = list(self.reglas)
        paso = 0

        if conocidos:
            log.append("Hechos iniciales: " + ", ".join(self.asig_f(l) for l in conocidos))
        else:
            log.append("No hay hechos iniciales.")

        progreso = True
        while progreso:
            progreso = False
            for r in pendientes:
                if all(a in conocidos for a in r.ant):
                    pendientes.remove(r)
                    disparadas.append(r.id)
                    paso += 1
                    porque = " y ".join(self.es_f(a) for a in r.ant)
                    nuevos = [c for c in r.cons if c not in conocidos]
                    if nuevos:
                        for c in nuevos:
                            conocidos[c] = r.id
                        concl = ", ".join(self.asig_f(c) for c in nuevos)
                        log.append(f"Paso {paso}: {r.id} se dispara porque {porque} → {concl}")
                    else:
                        log.append(f"Paso {paso}: {r.id} se dispara porque {porque} → (no aporta nada nuevo)")
                    progreso = True
                    break   # reinicia desde la primera regla: orden determinista

        # reglas que nunca se pudieron disparar
        no_disp = []
        for r in pendientes:
            faltan = [a for a in r.ant if a not in conocidos]
            no_disp.append((r.id, faltan))

        contradicciones = sorted({l[1:] if l.startswith("¬") else l
                                  for l in conocidos if neg(l) in conocidos})
        return {"log": log, "conocidos": conocidos, "disparadas": disparadas,
                "no_disparadas": no_disp, "contradicciones": contradicciones}

    def reporte_adelante(self):
        res = self.encadenar_adelante()
        out = ["=== ENCADENAMIENTO HACIA ADELANTE ==="] + res["log"]
        nuevos = [l for l, o in res["conocidos"].items() if o in res["disparadas"]]
        out.append("")
        if nuevos:
            out.append("Conclusiones deducidas: " + ", ".join(self.asig_f(l) for l in nuevos))
        else:
            out.append("No se dedujo nada nuevo.")
        for id_, faltan in res["no_disparadas"]:
            out.append(f"{id_} no se dispara: no se sabe que " + " ni ".join(self.es(f) for f in faltan))
        if res["contradicciones"]:
            out.append("⚠ CONTRADICCIÓN en: " + ", ".join(res["contradicciones"]))
        resumen = (f"Se dispararon {len(res['disparadas'])} reglas y se dedujeron {len(nuevos)} hechos nuevos."
                   + (" Hay una contradicción." if res["contradicciones"] else ""))
        return out, resumen

    # ------------------------------------------------------------------ ENCADENAMIENTO HACIA ATRÁS
    def _probar(self, meta, lineas):
        """Demuestra `meta` hacia atrás. Escribe la traza en `lineas`; devuelve (ok, cadena)."""
        probadas = {}   # memo de éxitos: literal -> True
        cadena = []     # pasos de la justificación, en orden de demostración

        def prove(lit, pila, nivel):
            s = "   " * nivel
            if lit in self.hechos:
                lineas.append(f"{s}✔ {self.es_f(lit)} es un HECHO")
                paso = f"{self.es(lit)} (hecho)"
                if paso not in cadena:
                    cadena.append(paso)
                return True
            if lit in probadas:
                lineas.append(f"{s}✔ {self.es_f(lit)} (ya demostrada antes)")
                return True
            if lit in pila:
                lineas.append(f"{s}✘ {self.es(lit)}: ciclo, ya se está intentando demostrar")
                return False
            candidatas = [r for r in self.reglas if lit in r.cons]
            if not candidatas:
                lineas.append(f"{s}✘ {self.es_f(lit)}: no es un hecho y ninguna regla lo concluye")
                return False
            lineas.append(f"{s}? Meta: {self.es_f(lit)} — reglas candidatas: "
                          + ", ".join(r.id for r in candidatas))
            for r in candidatas:
                lineas.append(f"{s}   Probando {r.id}: para concluir {self.asig(lit)} necesito "
                              + " y ".join(self.es(a) for a in r.ant))
                ok = True
                for a in r.ant:
                    if not prove(a, pila + [lit], nivel + 2):
                        ok = False
                        break
                if ok:
                    lineas.append(f"{s}✔ {self.es_f(lit)} se DEMUESTRA con {r.id}")
                    cadena.append(f"{r.id}: " + " y ".join(self.es(a) for a in r.ant)
                                  + f" → {self.asig(lit)}")
                    probadas[lit] = True
                    return True
                lineas.append(f"{s}   {r.id} falla")
            lineas.append(f"{s}✘ {self.es_f(lit)} NO se pudo demostrar")
            return False

        return prove(meta, [], 0), cadena

    def reporte_atras(self, meta):
        lineas = [f"=== ENCADENAMIENTO HACIA ATRÁS === Meta: {self.es_f(meta)}"]
        ok, cadena = self._probar(meta, lineas)
        lineas.append("")
        if ok:
            lineas.append(f"✅ SÍ se puede demostrar que {self.es(meta)}.")
            lineas.append("Cadena de razonamiento: " + "  →  ".join(cadena))
            resumen = f"Sí, se puede demostrar que {self.frase_literal(meta)}."
        else:
            lineas.append(f"❌ NO se puede demostrar que {self.es(meta)} con la base actual.")
            contrario = neg(meta)
            ok2, _ = self._probar(contrario, [])
            if ok2:
                lineas.append(f"   Pero sí se puede demostrar lo contrario ({self.es(contrario)}).")
                resumen = f"No se puede demostrar, pero sí se demuestra lo contrario: {self.frase_literal(contrario)}."
            else:
                resumen = f"No se puede demostrar que {self.frase_literal(meta)}."
        return lineas, resumen

    def frase_literal(self, lit):
        base = lit[1:] if lit.startswith("¬") else lit
        return ("no " if lit.startswith("¬") else "") + self.frase(base)

    # ------------------------------------------------------------------ metas en lenguaje natural
    PREFIJOS_META = ("se puede demostrar que ", "es verdad que ", "es cierto que ",
                     "puedo concluir que ", "demuestra que ", "demostrar que ")

    def parsear_meta(self, texto):
        t = texto.lower().strip().replace("¿", "").replace("?", "").strip()
        for p in self.PREFIJOS_META:
            if t.startswith(p):
                t = t[len(p):]
        if not t:
            return None
        # letra directa: "q" o "¬q"
        letras = set(self.tok.tabla_atomos.values())
        if t in letras or (t.startswith("¬") and t[1:] in letras):
            return t
        palabras = self.tok.segmentar_palabras(t)
        lit = self.tok.buscar_letra_atomo(palabras)
        if lit:
            return lit
        # aproximado: útil cuando el reconocimiento de voz cambia una palabra
        negado = bool(palabras) and palabras[0] == "no" and len(palabras) > 1
        cuerpo = " ".join(palabras[1:] if negado else palabras)
        cerca = difflib.get_close_matches(cuerpo, list(self.tok.tabla_atomos), n=1, cutoff=0.75)
        if cerca:
            letra = self.tok.tabla_atomos[cerca[0]]
            return "¬" + letra if negado else letra
        return None

    # ------------------------------------------------------------------ consistencia (reutiliza el árbol del 2do parcial)
    def consistencia(self):
        if not self.formulas:
            return True, 0
        motor = MotorInferencia()
        raiz = NodoArbolSemantico(self.formulas)
        motor.construir_arbol(raiz)
        motor.modelos_encontrados = []
        motor.recolectar_modelos(raiz)
        return bool(motor.modelos_encontrados), len(motor.modelos_encontrados)

    # ------------------------------------------------------------------ vistas
    def listar(self):
        out = ["=== ÁTOMOS ==="]
        for frase, letra in self.tok.tabla_atomos.items():
            out.append(f"  {letra} = «{frase}»")
        out.append("=== REGLAS ===")
        for r in self.reglas:
            out.append(f"  {r.id}: " + " ∧ ".join(r.ant) + " → " + " ∧ ".join(r.cons) + f"    [{r.texto}]")
        out.append("=== HECHOS ===")
        for l, t in self.hechos.items():
            out.append(f"  {l}    [{t}]")
        return out
