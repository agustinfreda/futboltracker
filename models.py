from sqlalchemy import Column, Integer, String, Text, Date, Boolean, ForeignKey, UniqueConstraint, CheckConstraint, Index, func
import re

from sqlalchemy.orm import relationship, validates
from database import Base


class Equipo(Base):
    __tablename__ = "equipos"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), unique=True, index=True, nullable=False)

    # Datos extra del club (pestaña DTs). Se borran junto con el club.
    dts = relationship("DT", back_populates="equipo", cascade="all, delete-orphan")
    escudo_rel = relationship("EquipoEscudo", uselist=False, cascade="all, delete-orphan")


class EquipoEscudo(Base):
    """Escudo de un club: una URL o una imagen chica en base64 (data URL).
    Va en la base y no en disco porque el disco de Render es efímero."""
    __tablename__ = "equipo_escudos"

    equipo_id = Column(Integer, ForeignKey("equipos.id"), primary_key=True)
    escudo = Column(Text, nullable=False)


class DT(Base):
    """Historial de directores técnicos de un club.
    El DT ACTUAL es el que tiene hasta = NULL (uno solo por club).
    Cuando lo echan y llega otro, al anterior se le pone 'hasta' y se crea
    una fila nueva: así queda toda la historia sin perder nada."""
    __tablename__ = "directores_tecnicos"

    id = Column(Integer, primary_key=True, index=True)
    equipo_id = Column(Integer, ForeignKey("equipos.id"), nullable=False, index=True)
    nombre = Column(String(150), nullable=False)
    desde = Column(Date, nullable=False)
    hasta = Column(Date, nullable=True)

    equipo = relationship("Equipo", back_populates="dts")


class Titulo(Base):
    """Título cargado A MANO en el palmarés (ej. campeón de la tabla anual,
    o un campeonato del que no viste la final). Los títulos que salen de
    finales cargadas NO se guardan acá: se calculan solos (ver palmares.py)."""
    __tablename__ = "palmares_titulos"
    __table_args__ = (
        UniqueConstraint("equipo_id", "competicion", "temporada", name="uq_palmares_titulo_unico"),
    )

    id = Column(Integer, primary_key=True, index=True)
    equipo_id = Column(Integer, ForeignKey("equipos.id", ondelete="CASCADE"), nullable=False, index=True)
    competicion = Column(String(150), nullable=False)
    temporada = Column(String(20), nullable=True)
    fecha = Column(Date, nullable=True)
    nota = Column(String(200), nullable=True)


class Clasico(Base):
    """Enfrentamiento clásico registrado entre dos clubes (ej. "Superclásico").
    Los partidos NO guardan nada del clásico: se reconocen solos comparando los
    nombres de local/visitante con este par de clubes, en cualquier orden. Por
    eso, editar un partido no rompe la marca de clásico mientras los equipos
    sigan siendo los mismos.
    El par se guarda siempre ordenado (equipo_a_id < equipo_b_id): así
    "River-Boca" y "Boca-River" son el mismo registro y el UniqueConstraint
    impide cargar dos veces el mismo enfrentamiento."""
    __tablename__ = "clasicos"
    __table_args__ = (
        UniqueConstraint("equipo_a_id", "equipo_b_id", name="uq_clasico_par"),
        CheckConstraint("equipo_a_id < equipo_b_id", name="ck_clasico_par_ordenado"),
    )

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(150), nullable=False)
    equipo_a_id = Column(Integer, ForeignKey("equipos.id", ondelete="CASCADE"), nullable=False, index=True)
    equipo_b_id = Column(Integer, ForeignKey("equipos.id", ondelete="CASCADE"), nullable=False, index=True)

    equipo_a = relationship("Equipo", foreign_keys=[equipo_a_id], lazy="joined")
    equipo_b = relationship("Equipo", foreign_keys=[equipo_b_id], lazy="joined")


class Estadio(Base):
    __tablename__ = "estadios"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(150), unique=True, index=True, nullable=False)
    ciudad = Column(String(100), nullable=True)


class Competicion(Base):
    __tablename__ = "competiciones"
    __table_args__ = (
        # Mismo nombre puede repetirse en distintas temporadas
        # (ej. "Liga Profesional" 2025 y "Liga Profesional" 2026),
        # pero no dos veces la misma temporada.
        UniqueConstraint("nombre", "temporada", name="uq_competicion_nombre_temporada"),
    )

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(150), nullable=False, index=True)
    temporada = Column(String(20), nullable=True)


class Instancia(Base):
    __tablename__ = "instancias"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), unique=True, index=True, nullable=False)


class Jugador(Base):
    __tablename__ = "jugadores"
    __table_args__ = (
        # Un jugador = una persona = una sola fila, sin importar el
        # club por el que haya anotado (eso se calcula por gol, no acá).
        UniqueConstraint("nombre", name="uq_jugador_nombre"),
    )

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(150), index=True, nullable=False)
    # Apodo opcional (ej. nombre "Facundo Herrera", apodo "Jagger"). Es solo
    # un dato extra para mostrar y buscar: la identidad sigue siendo el nombre.
    apodo = Column(String(100), nullable=True)
    nacionalidad = Column(String(100), nullable=True)
    posicion = Column(String(50), nullable=True)
    # Fecha de nacimiento: es el dato real. La edad se CALCULA a partir de
    # esta fecha cada vez que se consulta (ver _calcular_edad en main.py),
    # así nunca hay que actualizarla a mano cuando alguien cumple años.
    fecha_nacimiento = Column(Date, nullable=True)
    # LEGACY: edad cargada antes de existir fecha_nacimiento. Solo se usa
    # como respaldo mientras el jugador no tenga fecha; apenas se le carga
    # la fecha, este campo se pone en NULL y deja de usarse.
    edad = Column(Integer, nullable=True)
    # OJO: acá NO va equipo_actual. El club de un jugador queda fijado
    # por partido, en cada Gol (ver Gol.equipo más abajo), porque un
    # jugador puede cambiar de equipo con el tiempo. Ese club histórico
    # se calcula en el endpoint GET /jugadores/ leyendo sus goles, no
    # se guarda como campo fijo acá.

    # Relación con goles. cascade="all, delete-orphan" hace que al borrar
    # un jugador se borren automáticamente sus goles asociados.
    goles = relationship("Gol", back_populates="jugador", cascade="all, delete-orphan")


class Partido(Base):
    __tablename__ = "partidos"
    __table_args__ = (
        # Evita cargar el mismo partido dos veces.
        UniqueConstraint(
            "equipo_local", "equipo_visitante", "fecha_partido", "instancia",
            name="uq_partido_unico",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    competicion = Column(String(100), nullable=False)
    # Edición/temporada puntual de esa competición para este partido (ej.
    # "2026"), a elegir entre las ediciones ya cargadas para el nombre de
    # competición elegido, o vacía si no aplica. Es texto libre igual que
    # 'competicion', no FK contra Competicion (mismo criterio que el resto
    # de los campos de este modelo).
    temporada = Column(String(20), nullable=True)
    # Las dos partes de 'temporada' por separado. No se cargan a mano:
    # se completan solas cada vez que se asigna 'temporada'.
    edicion = Column(String(20), nullable=True)          # "Clausura"
    anio_temporada = Column(String(9), nullable=True)    # "2025"

    @validates("temporada")
    def _separar_temporada(self, _clave, valor):
        m = re.match(r"^(.*?)\s*(\d{4}(?:[/-]\d{2,4})?)?$", (valor or "").strip())
        self.edicion = (m.group(1) if m else valor) or None
        self.anio_temporada = m.group(2) if m else None
        return valor

    equipo_local = Column(String(100), nullable=False)
    equipo_visitante = Column(String(100), nullable=False)
    estadio = Column(String(150), nullable=True)
    instancia = Column(String(100), nullable=False)
    fecha_partido = Column(Date, nullable=False)

    # Para partidos de mata-mata que terminaron empatados (90' o 120')
    # y se definieron desde los doce pasos. No importa quién metió o
    # erró cada penal, solo si hubo definición por penales y quién
    # se quedó con el pase/título.
    penales = Column(Boolean, nullable=False, default=False)
    penales_ganador = Column(String(100), nullable=True)

    # Llave de ida y vuelta: si este partido es la VUELTA de una llave,
    # acá va el id del partido de IDA. El partido de ida no guarda nada
    # (se sabe que tiene vuelta porque otro partido apunta a él). Si se
    # borra la ida, la vuelta queda como partido suelto (SET NULL).
    partido_ida_id = Column(Integer, ForeignKey("partidos.id", ondelete="SET NULL"), nullable=True, index=True)

    # Al borrar un partido se borran sus goles automáticamente.
    goles = relationship("Gol", back_populates="partido", cascade="all, delete-orphan")


class Gol(Base):
    __tablename__ = "goles"
    __table_args__ = (
        # Evita cargar el mismo gol dos veces (mismo jugador, mismo
        # partido, mismo minuto).
        UniqueConstraint("partido_id", "jugador_id", "minuto", name="uq_gol_unico"),
    )

    id = Column(Integer, primary_key=True, index=True)
    partido_id = Column(Integer, ForeignKey("partidos.id"), nullable=False)
    jugador_id = Column(Integer, ForeignKey("jugadores.id"), nullable=False)
    # OJO: este campo guarda el equipo por el que anotó EN ESE PARTIDO
    # (sale de equipo_local/equipo_visitante al cargar el gol). Es
    # independiente del club "actual" del jugador (que ya ni existe como
    # campo): cada gol respeta el equipo con el que se jugó ese partido.
    equipo = Column(String(100), nullable=False)
    minuto = Column(String(20), nullable=False)
    tipo = Column(String(50), nullable=False, default="JUGADA")

    partido = relationship("Partido", back_populates="goles")
    jugador = relationship("Jugador", back_populates="goles")


# ==========================================
# ÍNDICES FUNCIONALES
# ==========================================
# En main.py, las validaciones de "ya existe" y varios filtros comparan
# con func.lower(columna) para ser case-insensitive. Un índice normal
# sobre la columna NO se usa en esa comparación, así que cada creación
# de equipo/estadio/competición/instancia/jugador termina haciendo un
# table scan para chequear duplicados. Estos índices funcionales
# arreglan eso (soportado en PostgreSQL y MySQL 8+; en MySQL 5.7 o
# SQLite se ignoran sin romper nada, simplemente no aceleran la query).
Index("ix_equipos_nombre_lower", func.lower(Equipo.nombre))
Index("ix_estadios_nombre_lower", func.lower(Estadio.nombre))
Index("ix_competiciones_nombre_lower", func.lower(Competicion.nombre))
Index("ix_instancias_nombre_lower", func.lower(Instancia.nombre))
Index("ix_jugadores_nombre_lower", func.lower(Jugador.nombre))

# Índices sobre columnas de texto usadas para filtrar/agrupar partidos
# y goles por equipo (equipo_local, equipo_visitante, Gol.equipo no son
# FK, son texto libre) y por competición/instancia/fecha, que hoy no
# tienen índice y se usan constantemente en WHERE, JOIN y GROUP BY.
Index("ix_partidos_equipo_local", Partido.equipo_local)
Index("ix_partidos_equipo_visitante", Partido.equipo_visitante)
Index("ix_partidos_competicion", Partido.competicion)
Index("ix_partidos_instancia", Partido.instancia)
Index("ix_partidos_fecha_partido", Partido.fecha_partido)
Index("ix_partidos_temporada", Partido.temporada)
Index("ix_goles_equipo", Gol.equipo)
Index("ix_goles_jugador_id", Gol.jugador_id)
Index("ix_goles_partido_id", Gol.partido_id)