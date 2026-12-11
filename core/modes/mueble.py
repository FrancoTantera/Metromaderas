"""Mueble paramétrico (Metromaderas): un módulo de placas — laterales, base, techo o fajas (echadas o verticales), estantes, divisiones,
fondo, zócalo y puertas — armado a partir de sus medidas, no de un modelo 3D. Cada placa es una pieza plana con sus
agujeros de unión. Lo que el router hace en la cara de arriba de la placa va en capas propias:

  DRILL   agujero ciego, estilo "drill:<Ø>:<prof>": un círculo en la cara que queda arriba en la máquina
  POCKET  ranura ciega, estilo "groove:<ancho>:<prof>": el eje de la ranura (la del fondo)

Un agujero pasante (confirmat) es un corte interior como cualquier otro. Los agujeros de canto (tarugo, minifix,
confirmat) no se pueden hacer con el router de 3 ejes: se cuentan en las notas, para hacerlos a mano o con taladro
horizontal.

Ejes del mueble: x = ancho (de izquierda a derecha mirándolo de frente), y = profundidad (0 = frente), z = alto.
El modelo que ve el 3D es una caja de esas medidas, centrada, como Lamina centra todo modelo."""
from __future__ import annotations
import numpy as np
from shapely.geometry import LineString, MultiPolygon, Point, box
from . import P, Mode, register
from ..model import Slice
from ..geometry import frame_xy, to_local

GROUP = "M"                     # no es un plano que corta el modelo: no entra en el chequeo de conexión de Lamina
FIT = 0.5                       # luz de una pieza que entra entre dos (estante móvil, fondo en ranura)

UNIONES = {"tarugo": "tarugo Ø8 × 30", "minifix": "minifix Ø15 con perno", "confirmat": "confirmat 7 × 50",
           "genifix": "Genifix (todo de cara, sin canto)"}

# Genifix, del plano del fabricante: el cuerpo va en un cajeado de cara de tres perforaciones Ø15,3 encadenadas (a 3,
# 14,5 y 26 mm del canto, la primera abre el canto), 10,7 de hondo; su perno roscado Ø6 sale por el canto a 5 mm de esa
# cara y entra 11 mm en la cara de la otra placa, en un agujero Ø5 (confirmado por el taller, igual que el canto abierto).
GENIFIX_CENTROS, GENIFIX_D, GENIFIX_PROF, GENIFIX_EJE = (3.0, 14.5, 26.0), 15.3, 10.7, 5.0
GENIFIX_PILOTO, GENIFIX_PILOTO_PROF = 5.0, 12.0


def circle(x, y, d):
    return Point(x, y).buffer(d / 2, quad_segs=16)


class Panel:
    """Una placa del mueble: su rectángulo en su propio plano (centrado en `center`, ejes `xa` y `ya` en el mundo; la
    cara que queda arriba en la máquina es la de la normal xa × ya) y lo que se le hace."""
    def __init__(self, label, center, xa, ya, w, h, t, note):
        self.label, self.w, self.h, self.t, self.note = label, w, h, t, note
        self.M = frame_xy(np.asarray(center, float), xa, ya)
        self.normal = self.M[:3, 2]
        self.holes = []         # (x, y, Ø, prof) locales; prof >= espesor = pasante
        self.grooves = []       # ((x0, y0), (x1, y1), ancho, prof) locales
        self.manual = []        # lo que no hace el router

    def loc(self, p):
        return to_local(self.M, [p])[0]

    def hole(self, p, d, depth):
        x, y = self.loc(p)
        if -1e-6 <= x + self.w / 2 <= self.w + 1e-6 and -1e-6 <= y + self.h / 2 <= self.h + 1e-6:
            self.holes.append((x, y, d, depth))

    def groove(self, a, b, width, depth):
        (x0, y0), (x1, y1) = self.loc(a), self.loc(b)
        hw, hh = self.w / 2, self.h / 2
        clip = lambda v, m: min(max(v, -m), m)
        self.grooves.append(((clip(x0, hw), clip(y0, hh)), (clip(x1, hw), clip(y1, hh)), width, depth))

    def faces_up(self, direction):
        """¿La cara de arriba en la máquina mira hacia `direction`?"""
        return float(np.dot(self.normal, direction)) > 0.5

    def slice(self, shift):
        M = self.M.copy(); M[:3, 3] += shift
        raw = MultiPolygon([box(-self.w / 2, -self.h / 2, self.w / 2, self.h / 2)])
        cuts, lines = [], []
        for x, y, d, depth in self.holes:
            if depth >= self.t - 1e-6:
                cuts.append(circle(x, y, d))
            else:
                lines.append((f"drill:{d:g}:{depth:g}", circle(x, y, d).exterior))
        for a, b, width, depth in self.grooves:
            lines.append((f"groove:{width:g}:{depth:g}", LineString([a, b])))
        return Slice(self.label, GROUP, M, self.t, raw=raw, cuts=cuts, lines=lines,
                     note=f"{self.note} {self.w:g} × {self.h:g}")


def spots(a, b, edge=37.0):
    """Dónde van las uniones a lo largo de un canto que va de `a` a `b` (mm): a 37 de cada punta, y una más en el medio
    si el canto pasa de 500. Un canto corto lleva una sola, en el medio."""
    L = b - a
    if 2 * edge + 40 >= L:
        return [a + L / 2]
    out = [a + edge, b - edge]
    if L > 500:
        out.insert(1, a + L / 2)
    return out


@register
class Mueble(Mode):
    name = "mueble"
    title = "Mueble paramétrico (Metromaderas)"
    description = ("Un módulo de placas armado por medidas: laterales, base, techo o fajas, estantes, divisiones, "
                   "fondo, zócalo y puertas, con los agujeros de la unión elegida. No usa el modelo cargado: lo arma de cero.")
    legend = ("LAT = lateral, BASE, TECHO, FAJA = faja de arriba, DIV = división, EST = estante, FONDO, ZOC = zócalo, "
              "PTA = puerta. Capa DRILL = agujeros ciegos (Ø y profundidad en el nombre del estilo), POCKET = ranuras.")
    rank = -10
    params = [
        P("ancho", "number", 600, "Ancho total del mueble (mm)", 100, 3000, 1, unit="mm", section="Medidas — el mueble por fuera"),
        P("alto", "number", 720, "Alto total, con zócalo (mm)", 100, 3000, 1, unit="mm"),
        P("profundidad", "number", 560, "Profundidad total, con fondo (mm)", 100, 1200, 1, unit="mm"),
        P("espesor", "number", 18, "Espesor de la placa del cuerpo y las puertas (mm)", 3, 50, 0.5, unit="mm",
          section="Material — espesores"),
        P("fondo", "choice", "ranurado", "Cómo va el fondo: en ranura dentro del cuerpo, clavado atrás, o sin fondo",
          choices=["ranurado", "clavado", "sin"], section="Armado — cómo se arma el cuerpo"),
        P("fondo_espesor", "number", 5.5, "Espesor del fondo (mm)", 2, 25, 0.5, unit="mm", show_if=("fondo", ["ranurado", "clavado"])),
        P("construccion", "choice", "laterales", "Qué placas son pasantes: laterales enteros con base y techo entre ellos, "
          "o base y techo enteros con los laterales entre ellos", choices=["laterales", "base y techo"],
          choice_labels={"laterales": "laterales pasantes", "base y techo": "base y techo pasantes"}),
        P("techo", "choice", "entero", "Arriba: un techo entero, dos fajas (bajo mesada) o nada",
          choices=["entero", "fajas", "sin"],
          choice_labels={"entero": "techo entero", "fajas": "dos fajas (bajo mesada)", "sin": "sin techo"}),
        P("fajas", "choice", "echadas", "Cómo van las fajas: echadas (acostadas, como un techo angosto) o verticales "
          "(paradas de canto, una adelante y otra atrás; las divisiones quedan entre ellas)",
          choices=["echadas", "verticales"], show_if=("techo", ["fajas"])),
        P("faja_ancho", "number", 100, "Ancho de cada faja (mm)", 40, 300, 1, unit="mm", label="ancho de faja",
          show_if=("techo", ["fajas"])),
        P("union", "choice", "minifix", "Herraje de unión del cuerpo", choices=list(UNIONES), label="unión",
          choice_labels=UNIONES),
        P("zocalo", "number", 0, "Alto del zócalo (mm): la base se levanta y adelante va una tapa. 0 = sin zócalo",
          0, 300, 1, unit="mm", label="zócalo"),
        P("divisiones", "int", 0, "Divisiones verticales: parten el interior en compartimientos iguales", 0, 8, 1,
          section="Interior — divisiones y estantes"),
        P("estantes", "int", 1, "Estantes en cada compartimiento", 0, 12, 1),
        P("estantes_fijos", "bool", False, "Fijos = atornillados con la unión del cuerpo; móviles = sobre soportes, "
          "con agujeros de 5 mm (sistema 32) y retirados 20 mm del frente", label="estantes fijos"),
        P("puertas", "int", 0, "Puertas al frente, de embutir encima (tapan los laterales)", 0, 4, 1,
          section="Frente — puertas"),
        P("luz", "number", 2, "Luz entre puertas y alrededor (mm)", 0, 10, 0.5, unit="mm", show_if=("puertas", [1, 2, 3, 4])),
    ]

    def build(self, ctx):
        p = ctx.p
        W, H, D, t = p["ancho"], p["alto"], p["profundidad"], p["espesor"]
        ft = p["fondo_espesor"] if p["fondo"] != "sin" else 0.0
        z0 = p["zocalo"]
        lat_full = p["construccion"] == "laterales"
        techo = p["techo"]
        if techo == "travesaños":                                  # trabajos guardados antes de llamarlas fajas
            techo = "fajas"
        hf = p.get("faja_ancho", 100)
        if not lat_full and techo != "entero":
            techo = "entero"
            ctx.notes_extra = "con base y techo pasantes el techo va entero"
        if not lat_full and z0:
            ctx.warnings.append("el zócalo se arma solo con laterales pasantes: con base y techo pasantes se dejó afuera")
            z0 = 0.0
        Dc = D - ft if p["fondo"] == "clavado" else D            # profundidad del cuerpo
        gw, gd, go = ft + FIT, 8.0, 15.0                          # ranura del fondo: ancho, profundidad, distancia al canto de atrás
        ranurado = p["fondo"] == "ranurado"
        yg = Dc - go - gw / 2                                     # eje de la ranura
        back = yg - gw / 2 - 1 if ranurado else Dc               # hasta dónde llega lo que va adentro, antes del fondo
        zb = z0 + t                                               # cara de arriba de la base
        zt = H - t if techo != "sin" else H                       # cara de abajo del techo (o arriba de todo)
        fv = lat_full and techo == "fajas" and p.get("fajas") == "verticales"
        if fv:
            zt = H                                                # las fajas paradas no tapan arriba: las divisiones suben hasta arriba
        fajas_v = []                                              # (faja, y de su cara de adentro, hacia dónde mira el interior)
        Wi = W - 2 * t
        X, Y, Z = np.eye(3)
        panels, manual = [], {}
        union = p["union"]

        def note_manual(what, n=1):
            manual[what] = manual.get(what, 0) + n

        def join(R, I, pts, into):
            """`I` apoya su canto en la cara de `R` en los puntos `pts` (mundo, en el plano medio de I); `into` es la
            dirección que va del canto hacia adentro de I."""
            for q in pts:
                q = np.asarray(q, float)
                up = R.faces_up(into)                             # la cara de R que toca a I queda arriba en la máquina
                if union == "tarugo":
                    R.hole(q, 8, 12) if up else note_manual("agujeros Ø8 de tarugo en la cara de abajo (dar vuelta la placa)")
                    note_manual("agujeros de canto Ø8 × 20 para tarugo")
                elif union == "minifix":
                    R.hole(q, 5, 11) if up else note_manual("pernos minifix en la cara de abajo (dar vuelta la placa)")
                    I.hole(q + into * 34, 15, 12.5)
                    note_manual("agujeros de canto Ø8 para el perno minifix")
                elif union == "confirmat":
                    R.hole(q, 7, R.t); note_manual("agujeros de canto Ø5 × 45 para confirmat")
                elif union == "genifix":
                    eje = q + I.normal * (I.t / 2 - GENIFIX_EJE)  # el perno corre a 5 mm de la cara de I que queda arriba
                    if up:
                        R.hole(eje, GENIFIX_PILOTO, GENIFIX_PILOTO_PROF)
                    else:
                        note_manual("agujeros del perno Genifix en la cara de abajo (dar vuelta la placa)")
                    for c in GENIFIX_CENTROS:
                        I.hole(q + into * c, GENIFIX_D, GENIFIX_PROF)

        # ---- cuerpo
        if lat_full:
            L = Panel("LAT-I", (t / 2, Dc / 2, H / 2), Y, Z, Dc, H, t, "lateral izquierdo")
            R = Panel("LAT-D", (W - t / 2, Dc / 2, H / 2), -Y, Z, Dc, H, t, "lateral derecho")
            B = Panel("BASE", (W / 2, Dc / 2, z0 + t / 2), X, Y, Wi, Dc, t, "base")
            panels += [L, R, B]
            for side, into in ((L, X), (R, -X)):
                x = t if side is L else W - t
                join(side, B, [(x, y, z0 + t / 2) for y in spots(0, Dc)], into)
        else:
            B = Panel("BASE", (W / 2, Dc / 2, t / 2), X, Y, W, Dc, t, "base")
            T = Panel("TECHO", (W / 2, Dc / 2, H - t / 2), X, -Y, W, Dc, t, "techo")
            hl = H - 2 * t
            L = Panel("LAT-I", (t / 2, Dc / 2, H / 2), Y, Z, Dc, hl, t, "lateral izquierdo")
            R = Panel("LAT-D", (W - t / 2, Dc / 2, H / 2), -Y, Z, Dc, hl, t, "lateral derecho")
            panels += [B, T, L, R]
            for side, x in ((L, t / 2), (R, W - t / 2)):
                join(B, side, [(x, y, t) for y in spots(0, Dc)], Z)
                join(T, side, [(x, y, H - t) for y in spots(0, Dc)], -Z)
        tops = []                                                 # lo de arriba, para unir divisiones
        if lat_full and techo == "entero":
            T = Panel("TECHO", (W / 2, Dc / 2, H - t / 2), X, -Y, Wi, Dc, t, "techo")
            panels.append(T); tops.append((T, 0, Dc))
            for side, into in ((L, X), (R, -X)):
                x = t if side is L else W - t
                join(side, T, [(x, y, H - t / 2) for y in spots(0, Dc)], into)
        elif fv:
            for k, (yc, xa, cara, into_d) in enumerate(((t / 2, -X, t, Y), (back - t / 2, X, back - t, -Y))):
                Fj = Panel(f"FAJA-{k + 1}", (W / 2, yc, H - hf / 2), xa, Z, Wi, hf, t,
                           "faja vertical de adelante" if k == 0 else "faja vertical de atrás")
                panels.append(Fj); fajas_v.append((Fj, cara, into_d))
                for side, into in ((L, X), (R, -X)):
                    x = t if side is L else W - t
                    join(side, Fj, [(x, yc, z) for z in spots(H - hf, H)], into)
        elif lat_full and techo == "fajas":
            for k, (ya, yb) in enumerate(((0, hf), (back - hf, back))):
                Tr = Panel(f"FAJA-{k + 1}", (W / 2, (ya + yb) / 2, H - t / 2), X, -Y, Wi, yb - ya, t, "faja echada")
                panels.append(Tr); tops.append((Tr, ya, yb))
                for side, into in ((L, X), (R, -X)):
                    x = t if side is L else W - t
                    join(side, Tr, [(x, y, H - t / 2) for y in spots(ya, yb)], into)
        elif not lat_full:
            tops.append((T, 0, Dc))
        if lat_full and z0 > 0:
            Zc = Panel("ZOC", (W / 2, t / 2, z0 / 2), -X, Z, Wi, z0, t, "zócalo")
            panels.append(Zc)
            for side, into in ((L, X), (R, -X)):
                x = t if side is L else W - t
                join(side, Zc, [(x, t / 2, z0 / 2)], into)

        # ---- fondo
        if ranurado:
            top = zt if techo == "entero" else H
            for pnl in (L, R):
                pnl.groove((pnl.M[0, 3], yg, z0 if lat_full else t), (pnl.M[0, 3], yg, H if lat_full else H - t), gw, gd)
            B.groove((t if lat_full else 0, yg, B.M[2, 3]), (W - t if lat_full else W, yg, B.M[2, 3]), gw, gd)
            if techo == "entero":
                T.groove((t if lat_full else 0, yg, T.M[2, 3]), (W - t if lat_full else W, yg, T.M[2, 3]), gw, gd)
            fh = (top - zb) + (gd - 1) * (2 if techo == "entero" else 1)
            fz = zb - (gd - 1) + fh / 2
            F = Panel("FONDO", (W / 2, yg, fz), X, Z, Wi + 2 * (gd - 1), fh, ft, "fondo en ranura")
            panels.append(F)
        elif p["fondo"] == "clavado":
            F = Panel("FONDO", (W / 2, Dc + ft / 2, H / 2 + z0 / 2), X, Z, W, H - z0, ft, "fondo clavado")
            panels.append(F)
            note_manual("clavos o grapas para el fondo", 1)

        # ---- divisiones y estantes
        n = p["divisiones"]
        cw = (Wi - n * t) / (n + 1)
        if cw < 60:
            ctx.errors.append(f"con {n} divisiones cada compartimiento queda de {cw:.0f} mm: sacá divisiones o agrandá el ancho")
            n, cw = 0, Wi
        sides = [(L, t)]                                          # (placa, x de la cara que mira al compartimiento siguiente)
        for k in range(n):
            xk = t + (k + 1) * cw + k * t + t / 2
            ya_d, yb_d = (t, back - t) if fv else (0, back)
            Dv = Panel(f"DIV-{k + 1}", (xk, (ya_d + yb_d) / 2, (zb + zt) / 2), Y, Z, yb_d - ya_d, zt - zb, t, "división")
            panels.append(Dv); sides.append((Dv, xk + t / 2))
            join(B, Dv, [(xk, y, zb) for y in spots(ya_d, yb_d)], Z)
            for Fj, cara, into_d in fajas_v:
                join(Fj, Dv, [(xk, cara, z) for z in spots(H - hf, H)], into_d)
            for Tp, ya, yb in tops:
                lo, hi = max(ya, 0), min(yb, back)
                if hi > lo:
                    join(Tp, Dv, [(xk, y, zt) for y in spots(lo, hi)], -Z)
        sides.append((R, W - t))
        ns = p["estantes"]
        for c in range(n + 1):
            (Lp, _xl), (Rp, _xr) = sides[c], sides[c + 1]
            x_left = t + c * (cw + t); x_right = x_left + cw
            for j in range(ns):
                ztop = H - hf if fv else zt
                zc = zb + (j + 1) * (ztop - zb) / (ns + 1)
                fijo = p["estantes_fijos"]
                ya, yb = (0.0, back) if fijo else (20.0, back - 1)
                w = cw if fijo else cw - 2 * FIT
                S = Panel(f"EST-{c + 1}.{j + 1}" if n else f"EST-{j + 1}", ((x_left + x_right) / 2, (ya + yb) / 2, zc), X, Y, w, yb - ya, t,
                          "estante fijo" if fijo else "estante")
                panels.append(S)
                for side, x, into in ((Lp, x_left, X), (Rp, x_right, -X)):
                    if fijo:
                        join(side, S, [(x, y, zc) for y in spots(ya, yb)], into)
                        continue
                    if not side.faces_up(into):
                        note_manual("agujeros Ø5 de soporte de estante del otro lado de una división (dar vuelta la placa)", 4)
                        continue
                    for y in (37, back - 37):
                        for dz in (-32, 0, 32):
                            side.hole((x, y, zc - t / 2 - 8 + dz), 5, 12)

        # ---- puertas
        nd, gap = p["puertas"], p["luz"]
        if nd:
            dh = H - z0 - 2 * gap
            dw = (W - (nd + 1) * gap) / nd
            for k in range(nd):
                xc = gap + dw / 2 + k * (dw + gap)
                Pd = Panel(f"PTA-{k + 1}", (xc, -gap - t / 2, z0 + gap + dh / 2), -X, Z, dw, dh, t, "puerta")
                panels.append(Pd)
                hinge_left = k < nd / 2 if nd > 1 else True
                if nd > 2 and 0 < k < nd - 1:
                    note_manual("puertas del medio sin bisagras marcadas: definí dónde van", 1)
                    continue
                cnt = 2 if dh < 900 else 3 if dh < 1600 else 4
                zs = [z0 + gap + 100 + i * (dh - 200) / (cnt - 1) for i in range(cnt)]
                xe = xc - dw / 2 + 22.5 if hinge_left else xc + dw / 2 - 22.5
                side = L if hinge_left else R
                xs = t if hinge_left else W - t
                for z in zs:
                    Pd.hole((xe, -gap - t / 2, z), 35, 12.5)
                    for y in (37, 69):
                        side.hole((xs, y, z), 5, 12)
                note_manual(f"bisagras cazoleta 35 ({cnt} por puerta)", cnt)

        shift = -np.array([W / 2, D / 2, H / 2])                  # el modelo del 3D está centrado
        if manual:
            say = "a mano o con taladro horizontal: " + ", ".join(f"{v} {k}" for k, v in manual.items())
            ctx.notes_extra = " · ".join(x for x in [ctx.notes_extra, say] if x)
        return [pn.slice(shift) for pn in panels]

    @staticmethod
    def fit_test(p):
        return False
