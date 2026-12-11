# Sistema experto – 3er parcial

Evidencia de progreso de sistema experto (favor de usar cuenta instituional): https://drive.google.com/drive/folders/1R-1EWFewcmxpUZ1XDCygaQ00fw0REnkm?usp=sharing 

Extiende el motor del 2do parcial (`El_Token_V5_1.py`: tokenizador de español → lógica proposicional + árbol semántico) con:

1. **Encadenamiento hacia adelante** – deduce todo lo posible y muestra el orden en que se dispara cada regla.
2. **Encadenamiento hacia atrás** – dada una meta, dice si se puede demostrar y muestra la cadena de reglas/submetas.
3. **Interfaz de voz** – dictar reglas, hechos o preguntas por micrófono; el sistema responde en voz.

## Archivos

| Archivo | Contenido |
|---|---|
| `El_Token_V5_1.py` | Motor del 2do parcial (con un parche, ver «Cambios al 2do parcial») |
| `encadenamiento.py` | `BaseConocimiento`: reglas/hechos, encadenamiento adelante y atrás |
| `voz.py` | `Voz`: SpeechRecognition (voz→texto) + pyttsx3 (texto→voz), con respaldo a teclado |
| `sistema_experto.py` | Programa principal (menú de comandos) |
| `demo_base.txt` | Base de ejemplo |
| `requirements.txt` | Dependencias de voz |

## Instalación

Requiere Python 3.9+.

```bash
cd 3er-parcial
py -m pip install -r requirements.txt
```

- **Windows:** si falla `PyAudio`: `pip install pipwin && pipwin install pyaudio`.
- **macOS:** `brew install portaudio` y luego `pip install pyaudio`.
- **Linux:** `sudo apt install portaudio19-dev espeak` y luego `pip install pyaudio`.
- El reconocimiento usa el servicio gratuito de Google, **necesita internet**.
- Sin las librerías o sin micrófono el programa **sigue funcionando por teclado**.

## Uso

```bash
py sistema_experto.py                              # teclado
py sistema_experto.py --archivo demo_base.txt     # cargar base desde archivo
py sistema_experto.py --archivo demo_base.txt --voz   # micrófono + respuestas habladas
py sistema_experto.py --solo-habla                 # escribes, responde en voz
```

Archivo de base: una oración por línea; lo que tiene «si … entonces …» es regla, el resto es hecho. `#` = comentario.

### Comandos (escritos o dictados)

| Comando                  |                         Ejemplo                        |
|--------------------------|--------------------------------------------------------|
| `regla <si … entonces …>`|`regla si llueve entonces hay trafico`                  |
| `hecho <afirmación>`     | `hecho no hay trafico`                                 |
| `adelante`               | encadenamiento hacia adelante                          |
| `pregunta <meta>`        | `pregunta voy a trabajar` (también `¿voy a trabajar?`) |
| `consistencia`           | revisa la base con el árbol semántico del 2do parcial  |
| `mostrar`, `limpiar`, `ayuda`, `salir`|                                           |

Sin prefijo: «si … entonces …» se toma como regla, lo que termine en «?» como pregunta y lo demás como hecho.

### Encadenamiento hacia adelante

Parte de los hechos y dispara reglas hasta que ya no se pueda deducir nada. Siempre dispara la primera regla aplicable, así que el orden es determinista.

```
Paso 1: R1 se dispara porque p es V («hace buen clima») → q = V («salgo temprano»)
Paso 2: R2 se dispara porque q es V y r es F («hay trafico») → s = V («llego a tiempo»)
Paso 3: R3 se dispara porque s es V → t = V («voy a trabajar»)
R4 no se dispara: no se sabe que u es V
```
Además reporta las reglas que nunca se dispararon (y qué les faltó) y avisa si deduce un átomo y su negación (contradicción).

### Encadenamiento hacia atrás

Dada una meta, busca si es un hecho o si alguna regla la concluye, y demuestra sus premisas como submetas (con sangría), con detección de ciclos. Muestra la traza completa y la cadena final:

```
✅ SÍ se puede demostrar que t es V.
Cadena: p es V (hecho) → R1: p es V → q = V → r es F (hecho) → R2: ... → s = V → R3: s es V → t = V
```
Si no se puede, lo dice y avisa si sí se puede demostrar lo contrario.

### Voz

Con `--voz`: se dicta el comando completo («regla si llueve entonces hay tráfico», «pregunta voy a trabajar», «adelante») y el sistema responde en voz con un resumen; el detalle queda en pantalla. Los comandos de voz son los mismos que los escritos. Para preguntas, el reconocimiento no escribe «?», por eso se usa el prefijo «pregunta».

## Cómo se traducen las reglas

El tokenizador del 2do parcial convierte cada oración a lógica; luego `encadenamiento.py` la lee con `AnalizadorFormulas`:

- Regla `A → B`: `A` es conjunción de literales (átomo o ¬átomo); un `∨` en `A` se expande en reglas alternativas (`R1.1`, `R1.2`). `B` es conjunción de literales.
- `A ↔ B` se parte en dos reglas (`R2a`, `R2b`).
- Hecho: átomo, ¬átomo o conjunción de ellos.

### Limitaciones

- Son reglas tipo Horn extendidas: un consecuente con `∨` no se admite (se avisa y se ignora).
- Cada átomo debe escribirse con la **misma frase** en reglas, hechos y preguntas. En preguntas se tolera una pequeña diferencia (coincidencia aproximada).
- Las palabras `y`, `o`, `e`, `u`, `no`, `si` dentro de un átomo lo parten (limitación heredada del tokenizador).
- Se amplió el máximo de átomos de 11 a 24 letras.

## Cambios al 2do parcial

En `El_Token_V5_1.py` (copia de esta carpeta) se agregó la función `_neg()`. Antes, al negar una subfórmula compuesta escribía `¬p∨q` en lugar de `¬(p∨q)`, y el comando `consistencia` podía dar «consistente» para una base contradictoria. El resto del archivo es igual.
