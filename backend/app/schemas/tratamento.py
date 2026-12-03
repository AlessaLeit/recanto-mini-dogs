"""
Tratamento (limpeza, padronização e validação) dos dados digitados em cadastros.

Usado pelos schemas de Cliente e Cachorro, para que a regra valha para qualquer
entrada (tela, API), e não só para o formulário.
"""
import re
from typing import Optional

# Palavras que ficam em minúsculas no meio de nomes ("Maria da Silva", "Pão de Açúcar")
_PARTICULAS = {"de", "da", "do", "das", "dos", "e", "d'"}


def limpar_espacos(valor: Optional[str]) -> Optional[str]:
    """Remove espaços das pontas e repetidos no meio. Vazio vira None."""
    if valor is None:
        return None
    valor = re.sub(r"\s+", " ", str(valor)).strip()
    return valor or None


def _capitalizar_palavra(palavra: str) -> str:
    # Trata hífen e apóstrofo: "ana-maria" -> "Ana-Maria", "d'ávila" -> "D'Ávila"
    return re.sub(
        r"[^\W\d_]+",
        lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(),
        palavra,
    )


def formatar_nome(valor: Optional[str], obrigatorio: bool = True) -> Optional[str]:
    """
    Padroniza nomes de pessoas, pets e raças: "  maria  DA silva " -> "Maria da Silva".
    Exige ao menos uma letra (recusa "123" ou "!!!").
    """
    texto = limpar_espacos(valor)
    if texto is None:
        if obrigatorio:
            raise ValueError("Informe o nome")
        return None
    if not re.search(r"[^\W\d_]", texto):
        raise ValueError("O nome precisa ter letras")
    if re.search(r"[<>{}\[\]\\|;=@#$%^*_+~`]", texto):
        raise ValueError("O nome tem caracteres que não são permitidos")
    palavras = []
    for i, p in enumerate(texto.split(" ")):
        if i > 0 and p.lower() in _PARTICULAS:
            palavras.append(p.lower())
        else:
            palavras.append(_capitalizar_palavra(p))
    return " ".join(palavras)


def formatar_whatsapp(valor: Optional[str]) -> Optional[str]:
    """
    Aceita o número digitado de qualquer jeito ("11987654321", "+55 (11) 98765-4321",
    "11 9876-54321") e guarda como "(11) 98765-4321" (ou "(11) 3456-7890" para fixo).
    """
    texto = limpar_espacos(valor)
    if texto is None:
        return None
    digitos = re.sub(r"\D", "", texto)
    if len(digitos) in (12, 13) and digitos.startswith("55"):
        digitos = digitos[2:]  # remove o código do país
    if len(digitos) not in (10, 11):
        raise ValueError("WhatsApp inválido: informe o DDD e o número, ex.: (11) 98765-4321")
    ddd, numero = digitos[:2], digitos[2:]
    if ddd[0] == "0" or ddd == "00":
        raise ValueError("WhatsApp inválido: DDD incorreto")
    if len(numero) == 9:
        if numero[0] != "9":
            raise ValueError("WhatsApp inválido: celular com 9 dígitos deve começar com 9")
        return f"({ddd}) {numero[:5]}-{numero[5:]}"
    if numero[0] in "01":
        raise ValueError("WhatsApp inválido: número incorreto")
    return f"({ddd}) {numero[:4]}-{numero[4:]}"


def formatar_texto_livre(valor: Optional[str]) -> Optional[str]:
    """Endereço, observações etc.: só tira espaços sobrando; vazio vira None."""
    if valor is None:
        return None
    # Mantém quebras de linha em observações, mas tira espaços repetidos nas linhas
    linhas = [re.sub(r"[ \t]+", " ", l).strip() for l in str(valor).replace("\r", "").split("\n")]
    texto = "\n".join(linhas).strip()
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto or None


def formatar_endereco(valor: Optional[str]) -> Optional[str]:
    """Endereço: espaços limpos e iniciais maiúsculas ("rua das  flores, 123" -> "Rua das Flores, 123")."""
    texto = limpar_espacos(valor)
    if texto is None:
        return None
    palavras = []
    for i, p in enumerate(texto.split(" ")):
        palavras.append(p.lower() if i > 0 and p.lower() in _PARTICULAS else _capitalizar_palavra(p))
    return " ".join(palavras)
