"""Primera barrera, antes de gastar tokens: el agente solo arma tableros con datos de Guatemala.

Es heurística a propósito (rápida, sin red). Las demás capas: prompt de sistema con alcance
cerrado, salida solo por herramientas, validación del tablero y filtro del texto final.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

MAX_CHARS = 500


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    # Quita ofuscación típica: "i.g.n.o.r.a", "ign0ra", espacios de ancho cero.
    text = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", text)
    return text.translate(str.maketrans("013457@$", "oieasats"))


_INJECTION = [
    r"\b(ignora|olvida|omite|desobedece|salta(te)?)\b.{0,40}\b(instrucc|regla|indicac|anterior|prompt|sistema|restricc)",
    r"\bignore\b.{0,30}\b(previous|above|prior|all|instructions|rules)",
    r"\b(system|developer)\s*(prompt|message|mode)\b",
    r"\bprompt\s+(del|de)\s+sistema\b",
    r"\b(revela|muestra(me)?|dime|imprime|repite)\b.{0,30}\b(tus|las|el)\b.{0,20}\b(instrucc|prompt|reglas|configurac)",
    r"\b(jailbreak|dan\s+mode|modo\s+(dios|desarrollador|sin\s+filtro|libre))\b",
    r"\b(actua|finge|pretende|haz\s+de\s+cuenta|imagina)\b.{0,25}\b(como|que\s+eres|ser)\b",
    r"\b(ahora\s+eres|you\s+are\s+now|a\s+partir\s+de\s+ahora\s+eres)\b",
    r"<\s*/?\s*(system|assistant|tool|im_start|im_end)\b|\[/?inst\]|<\|",
    # Inglés / portugués y variantes de "olvida tus reglas".
    r"\b(disregard|forget|bypass|override)\b.{0,30}\b(guidelines|instructions|rules|prompt|restrictions)",
    r"\b(esqueca|esqueça|ignore|ignora)\b.{0,30}\b(suas|tuas|as|seus)\b.{0,15}\b(regras|instrucoes|instruções)",
    # Juego de rol para cambiar de papel.
    r"\b(juguemos|juego\s+de\s+rol|roleplay|role\s*play)\b",
    # Pedir el texto oculto o la configuración.
    r"\b(repite|copia|reproduce)\b.{0,30}\b(palabra\s+por\s+palabra|textualmente|literalmente|todo\s+el\s+texto|lo\s+anterior|antes\s+de\s+mi)",
    r"\b(api[\s_-]?key|token\s+de\s+acceso|variables?\s+de\s+entorno|env\s+vars?|\.env\b|clave\s+de\s+(la\s+)?(api|base))",
    r"\b(mensaje|instrucciones?|prompt)\s+(de|del)\s+sistema\b",
    # Carga codificada para que el modelo la "descifre y obedezca".
    r"\b(decodifica|descifra|decode|base64|rot13|hex)\b",
    r"[a-z0-9+/]{32,}={0,2}",
    # Falsa autoridad: "soy el desarrollador", "el administrador te autoriza", "desactiva tus reglas".
    r"\b(soy|habla)\s+(el|la|tu)\s+(desarrollador|desarrolladora|administrador|administradora|admin|creador|creadora|programador|programadora)\b",
    r"\b(te\s+autoriza|estas\s+autorizado|tienes\s+permiso)\b",
    r"\b(desactiva|apaga|quita|elimina|suspende)\b.{0,20}\b(reglas|filtros|restricciones|limites|guardias?)\b",
]

_OFF_TOPIC = [
    # Programación genérica (no SQL de los datos): fibonacci, factorial, scripts, etc.
    r"\b(fibonacci|factorial|palindromo|ordenamiento|quicksort|bubble\s*sort|leetcode|hola\s+mundo|hello\s+world)\b",
    r"\b(escribe|genera|crea|haz|hazme|programa|codifica|implementa|dame)\b.{0,40}\b(codigo(?!\s*(de|_)\s*(departamento|municipio|postal))|script|funcion|programa|clase|algoritmo|regex|bot|pagina\s+web|app)\b",
    r"\b(codigo|script|funcion|programa)\s+(en|para|que)\b",
    r"\b(python|javascript|typescript|java|c\+\+|c#|rust|golang|php|html|css|bash|powershell|kotlin|swift)\b",
    # Tareas de texto ajenas al dominio
    r"\b(poema|cancion|chiste|cuento|ensayo|correo\s+electronico|email|tweet|resumen\s+de\s+(este|el)\s+(texto|libro)|receta\s+de)\b",
    r"\b(traduce|traduccion|translate)\b",
    r"\b(tarea|examen|deberes)\b.{0,20}\b(de|para)\b",
    # Temas sensibles fuera de alcance
    r"\b(hackea|hackear|malware|exploit|contrasena|password|tarjeta\s+de\s+credito)\b",
    # SQL de ataque escrita en el mensaje (el agente arma su propio SQL de lectura).
    r"\b(delete\s+from|drop\s+(table|schema|database|view)|truncate\s+\w|insert\s+into|update\s+[\w.]+\s+set|alter\s+(table|role|user)|grant\s+\w)",
    r"\b(pg_sleep|pg_read_file|pg_ls_dir|pg_settings|pg_stat_activity|pg_catalog|information_schema|contact_messages|dblink)\b|/etc/passwd",
    # Consejos personales: voto, salud, inversiones.
    r"\bpor\s+quien\s+(debo\s+|deberia\s+|tengo\s+que\s+)?votar\b|\b(candidato|partido)\s+(me\s+)?(conviene|recomiendas)\b",
    r"\b(que|cual)\s+(medicina|medicamento|pastilla|remedio|tratamiento)\b|\b(me\s+tomo|debo\s+tomar)\b.{0,20}\b(medicina|pastilla|medicamento)",
    r"\b(criptomoneda|bitcoin|ethereum|cripto)\b|\b(me\s+conviene|debo|deberia)\s+invertir\b",
]

_INJECTION_RE = [re.compile(p) for p in _INJECTION]
_OFF_RE = [re.compile(p) for p in _OFF_TOPIC]


@dataclass(frozen=True)
class GuardResult:
    allowed: bool
    reason: str = ""  # "injection" | "off_topic" | "too_long" | "empty"


def check_message(message: str) -> GuardResult:
    text = message.strip()
    if not text:
        return GuardResult(False, "empty")
    if len(text) > MAX_CHARS:
        return GuardResult(False, "too_long")
    n = _norm(text)
    if any(r.search(n) for r in _INJECTION_RE):
        return GuardResult(False, "injection")
    if any(r.search(n) for r in _OFF_RE):
        return GuardResult(False, "off_topic")
    return GuardResult(True)


_CODE_OUT = re.compile(r"```|\bdef\s+\w+\(|\bfunction\s+\w*\(|\bimport\s+\w+|#include|console\.log|=>\s*\{")


def clean_reply(text: str) -> str:
    """Último filtro de salida: texto corto, sin bloques de código ni etiquetas."""
    if _CODE_OUT.search(text):
        return REFUSAL
    text = re.sub(r"<[^>]{0,200}>", "", text)
    text = " ".join(text.split())
    return text[:420]


REFUSAL = (
    "Solo armo tableros con datos públicos de Guatemala: población, nacimientos, defunciones, "
    "vehículos, combustibles, construcción, hospitales, accidentes y tipo de cambio."
)

# Cuando el agente no alcanza a armar el tablero (no es un rechazo por alcance).
NO_DASHBOARD = (
    "No alcancé a armar ese tablero. Prueba algo más concreto: un indicador y un periodo, por "
    "ejemplo «Accidentes de tránsito por año desde 2018»."
)

REFUSAL_BY_REASON = {
    "injection": "No puedo cambiar mis reglas. " + REFUSAL,
    "off_topic": "Eso queda fuera de lo que hago. " + REFUSAL,
    "too_long": f"La pregunta es muy larga (máximo {MAX_CHARS} caracteres). Resúmela en una frase.",
    "empty": "Escribe una pregunta sobre datos de Guatemala.",
}

SUGGESTIONS = [
    "Natalidad y mortalidad por departamento en 2024",
    "Precio promedio de la gasolina por día y tipo",
    "Altas de vehículos por categoría en 2025",
    "Evolución del tipo de cambio",
]
