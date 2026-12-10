"""
Interfaz de voz: voz -> texto (SpeechRecognition) y texto -> voz (pyttsx3).

Si faltan las librerías o no hay micrófono, cae automáticamente a teclado/pantalla
para que el sistema siga funcionando.
"""
try:
    import speech_recognition as sr
except Exception:          # librería no instalada
    sr = None

try:
    import pyttsx3
except Exception:
    pyttsx3 = None


class Voz:
    def __init__(self, idioma="es-MX", usar_microfono=True, usar_voz=True):
        self.idioma = idioma
        self.reconocedor = None
        self.motor = None
        self.mic_ok = False
        self.habla_ok = False

        if usar_microfono and sr is not None:
            try:
                self.reconocedor = sr.Recognizer()
                self.reconocedor.pause_threshold = 1.0
                with sr.Microphone() as fuente:     # falla si no hay PyAudio / micrófono
                    self.reconocedor.adjust_for_ambient_noise(fuente, duration=0.5)
                self.mic_ok = True
            except Exception as e:
                print(f"[VOZ] Micrófono no disponible ({type(e).__name__}); se usará el teclado.")
        elif usar_microfono:
            print("[VOZ] Falta SpeechRecognition; se usará el teclado.")

        if usar_voz and pyttsx3 is not None:
            try:
                self.motor = pyttsx3.init()
                self.motor.setProperty("rate", 165)
                for v in self.motor.getProperty("voices"):
                    nombre = (v.name or "").lower() + " " + str(getattr(v, "languages", "")).lower()
                    if "spanish" in nombre or "español" in nombre or "es_" in nombre or "es-" in nombre:
                        self.motor.setProperty("voice", v.id)
                        break
                self.habla_ok = True
            except Exception as e:
                print(f"[VOZ] Síntesis de voz no disponible ({type(e).__name__}); solo se mostrará texto.")
        elif usar_voz:
            print("[VOZ] Falta pyttsx3; las respuestas solo se mostrarán en pantalla.")

    # --------------------------------------------------------------- salida
    def hablar(self, texto):
        """Muestra el texto y, si se puede, lo dice en voz alta."""
        print(f"🔊 {texto}")
        if self.habla_ok:
            try:
                self.motor.say(texto)
                self.motor.runAndWait()
            except Exception:
                self.habla_ok = False

    # --------------------------------------------------------------- entrada
    def escuchar(self, indicador="> "):
        """Devuelve texto: dictado por micrófono o escrito, según disponibilidad."""
        if not self.mic_ok:
            return input(indicador).strip()
        print("🎤 Escuchando... (habla ahora)")
        try:
            with sr.Microphone() as fuente:
                audio = self.reconocedor.listen(fuente, timeout=8, phrase_time_limit=15)
            texto = self.reconocedor.recognize_google(audio, language=self.idioma)
            print(f"📝 Entendí: «{texto}»")
            return texto.strip()
        except sr.WaitTimeoutError:
            print("(no escuché nada)")
            return ""
        except sr.UnknownValueError:
            self.hablar("No te entendí, repítelo por favor.")
            return ""
        except sr.RequestError as e:
            # Google Web Speech necesita internet
            print(f"[VOZ] Falló el reconocimiento ({e}); escribe el comando.")
            return input(indicador).strip()
