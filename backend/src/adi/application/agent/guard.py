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
