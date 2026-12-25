from django import template
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()

TRAZOS = {
    "buscar": '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "tema": '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.500 6.500 0 0 0 10.500 10.500Z"/>',
    "corazon": '<path d="M12 20s-7.500-4.600-9-9.200C1.900 7.300 4.200 4.500 7.300 4.500c2 0 3.700 1.100 4.700 2.800 1-1.700 2.700-2.800 4.700-2.800 3.100 0 5.400 2.800 4.300 6.300C19.500 15.400 12 20 12 20Z"/>',
    "sonido": '<path d="M4 9.500v5h3.500L12 18.500v-13L7.500 9.500H4Z"/><path d="M15.500 9a4.200 4.200 0 0 1 0 6M18 6.500a7.800 7.800 0 0 1 0 11"/>',
    "brillo": '<path d="M12 3l1.900 5.600L19.500 10.500l-5.600 1.900L12 18l-1.900-5.600L4.500 10.500l5.600-1.900L12 3ZM19 16v4M17 18h4"/>',
    "derecha": '<path d="M5 12h13M12.500 6l6 6-6 6"/>',
    "izquierda": '<path d="M19 12H6M11.500 6l-6 6 6 6"/>',
    "sube": '<path d="M12 19V6M6 11.500l6-6 6 6"/>',
    "baja": '<path d="M12 5v13M6 12.500l6 6 6-6"/>',
    "cerrar": '<path d="M6 6l12 12M18 6 6 18"/>',
    "mas": '<path d="M12 5v14M5 12h14"/>',
    "dado": '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M9 9h.01M15 15h.01M15 9h.01M9 15h.01"/>',
}


@register.simple_tag
def icono(nombre):
    return mark_safe(f'<svg class="icono" viewBox="0 0 24 24" aria-hidden="true">{TRAZOS[nombre]}</svg>')


@register.simple_tag
def bola(clase=""):
    return format_html(
        '<svg class="bola {}" viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="14.500" fill="#fff"/>'
        '<path d="M1.500 16a14.500 14.500 0 0 1 29 0Z" fill="#e2372f"/><path d="M1.500 16h29" stroke="#101c3d" stroke-width="3"/>'
        '<circle cx="16" cy="16" r="14.500" fill="none" stroke="#101c3d" stroke-width="3"/>'
        '<circle cx="16" cy="16" r="4.500" fill="#fff" stroke="#101c3d" stroke-width="3"/></svg>',
        clase,
    )


@register.simple_tag
def tipo(t, enlace=True):
    if enlace:
        return format_html(
            '<a class="tipo" style="--c:{};--t:{}" href="{}?tipo={}">{}</a>',
            t.color, t.tinta, reverse("pokedex"), t.slug, t.nombre,
        )  # fmt: skip
    return format_html('<span class="tipo" style="--c:{};--t:{}">{}</span>', t.color, t.tinta, t.nombre)


@register.simple_tag
def colores(p):
    """Variables CSS con los colores del primer y segundo tipo (o el mismo, algo más claro)."""
    t1, t2 = p.tipo1, p.tipo2
    segundo = t2.color if t2 else f"color-mix(in oklab, {t1.color} 78%, #fff)"
    tinta2 = t2.tinta if t2 else t1.tinta
    return format_html("--c1:{};--c2:{};--t1:{};--t2:{}", t1.color, mark_safe(segundo), t1.tinta, tinta2)


@register.simple_tag
def arte(numero, tam=256, variante="normal"):
    return reverse("imagen", args=[numero, tam, variante])


@register.filter
def signo(m):
    return {0: "×0", 0.25: "×¼", 0.5: "×½", 1: "×1", 2: "×2", 4: "×4"}[m]


@register.filter
def clase_dano(m):
    return {0: "x0", 0.5: "x05", 2: "x2"}.get(m, "")


@register.filter
def juntos(a, b):
    return [a, b]
