import streamlit as st
import sqlite3
from datetime import datetime
from PIL import Image
from streamlit_drawable_canvas import st_canvas
import io


# =========================================================
# CONFIGURACIÓN
# =========================================================

st.set_page_config(
    page_title="IQ - Control de Equipos",
    page_icon="",
    layout="centered"
)


# =========================================================
# INTERFAZ AZUL Y BLANCA
# =========================================================

st.markdown("""
<style>
    .stApp {
        background-color: #FFFFFF;
    }

    h1, h2, h3 {
        color: #0057A8;
    }

    .stButton > button {
        background-color: #0057A8;
        color: white;
        border-radius: 8px;
        border: none;
        font-weight: bold;
    }

    .stButton > button:hover {
        background-color: #003F7D;
        color: white;
    }

    div[data-baseweb="tab"] {
        color: #0057A8;
    }

    .stRadio label {
        color: #0057A8;
        font-weight: bold;
    }

    hr {
        border-color: #0057A8;
    }
</style>
""", unsafe_allow_html=True)


# =========================================================
# BASE DE DATOS
# =========================================================

conexion = sqlite3.connect(
    "equipos.db",
    check_same_thread=False
)

cursor = conexion.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS movimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo TEXT NOT NULL,
    fecha TEXT NOT NULL,
    representante TEXT NOT NULL,
    equipo TEXT NOT NULL,
    serie TEXT NOT NULL,
    nombre_recibe TEXT NOT NULL,
    nombre_entrega TEXT NOT NULL,
    documento TEXT NOT NULL,
    firma BLOB,
    foto BLOB
)
""")

conexion.commit()

# Agregar la columna foto si la base de datos ya existía
try:
    cursor.execute("ALTER TABLE movimientos ADD COLUMN foto BLOB")
    conexion.commit()
except sqlite3.OperationalError:
    pass


# =========================================================
# FUNCIONES
# =========================================================

def equipo_dentro(serie):

    cursor.execute("""
        SELECT id
        FROM movimientos
        WHERE serie = ?
        AND tipo = 'INGRESO'
        AND id > COALESCE(
            (
                SELECT MAX(id)
                FROM movimientos
                WHERE serie = ?
                AND tipo = 'SALIDA'
            ), 0
        )
        ORDER BY id DESC
        LIMIT 1
    """, (serie, serie))

    return cursor.fetchone() is not None


def guardar_movimiento(
    tipo,
    representante,
    equipo,
    serie,
    recibe,
    entrega,
    documento,
    firma,
    foto=None
):

    fecha = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    cursor.execute("""
        INSERT INTO movimientos (
            tipo,
            fecha,
            representante,
            equipo,
            serie,
            nombre_recibe,
            nombre_entrega,
            documento,
            firma,
            foto
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        tipo,
        fecha,
        representante,
        equipo,
        serie,
        recibe,
        entrega,
        documento,
        firma,
        foto
    ))

    conexion.commit()


def convertir_firma(imagen):

    if imagen is None:
        return None

    buffer = io.BytesIO()

    imagen.save(
        buffer,
        format="PNG"
    )

    return buffer.getvalue()


def eliminar_movimiento(id_movimiento):

    cursor.execute(
        "DELETE FROM movimientos WHERE id = ?",
        (id_movimiento,)
    )

    conexion.commit()


def obtener_firma(canvas):

    if canvas.image_data is None:
        return None

    imagen = Image.fromarray(
        canvas.image_data.astype("uint8")
    )

    return convertir_firma(imagen)


# =========================================================
# ENCABEZADO
# =========================================================

st.title("IQ")

st.subheader(
    "Control de ingreso y salida de equipos"
)

st.divider()


# =========================================================
# MENÚ
# =========================================================

opcion = st.radio(
    "Seleccione una opción:",
    [
        "Ingreso de equipo",
        "Salida de equipo",
        "Historial"
    ],
    horizontal=True
)


# =========================================================
# INGRESO
# =========================================================

if opcion == "Ingreso de equipo":

    st.header("Ingreso de equipo")

    representante = st.text_input(
        "Representante del equipo"
    )

    equipo = st.text_input(
        "Equipo"
    )

    serie = st.text_input(
        "Número de serie"
    )

    recibe = st.text_input(
        "Nombre de quien recibe"
    )

    entrega = st.text_input(
        "Nombre de quien entrega"
    )

    documento = st.text_input(
        "Número de documento"
    )

    st.subheader("Foto del equipo")

    foto_equipo = st.camera_input(
        "Tomar foto del equipo"
    )

    st.subheader("Firma")

    canvas = st_canvas(
        fill_color="rgba(255,255,255,0)",
        stroke_width=3,
        stroke_color="#000000",
        background_color="#FFFFFF",
        height=250,
        width=600,
        drawing_mode="freedraw",
        key="firma_ingreso"
    )

    if st.button(
        "Registrar ingreso",
        use_container_width=True
    ):

        if not representante or not equipo or not serie:

            st.error(
                "Complete los datos del equipo."
            )

        elif not recibe or not entrega:

            st.error(
                "Complete los nombres."
            )

        elif not documento:

            st.error(
                "Ingrese el número de documento."
            )

        elif equipo_dentro(serie):

            st.error(
                f"El equipo con serie {serie} "
                "ya se encuentra dentro de la clínica."
            )

        elif canvas.image_data is None:

            st.error(
                "Debe realizar la firma."
            )

        else:

            firma = obtener_firma(canvas)

            foto = None
            if foto_equipo is not None:
                foto = foto_equipo.getvalue()

            guardar_movimiento(
                "INGRESO",
                representante,
                equipo,
                serie,
                recibe,
                entrega,
                documento,
                firma,
                foto
            )

            st.success(
                f"El equipo {equipo} "
                f"(serie {serie}) fue registrado correctamente."
            )


# =========================================================
# SALIDA
# =========================================================

elif opcion == "Salida de equipo":

    st.header("Salida de equipo")

    serie = st.text_input(
        "Número de serie"
    )

    entrega = st.text_input(
        "Nombre de quien entrega"
    )

    recibe = st.text_input(
        "Nombre de quien recibe"
    )

    documento = st.text_input(
        "Número de documento"
    )


    # =====================================================
    # BUSCAR EQUIPO
    # =====================================================

    equipo_actual = ""
    representante_actual = ""
    foto_actual = None
    equipo_encontrado = False

    if serie:

        cursor.execute("""
            SELECT equipo, representante, foto
            FROM movimientos
            WHERE serie = ?
            AND tipo = 'INGRESO'
            AND id > COALESCE(
                (
                    SELECT MAX(id)
                    FROM movimientos
                    WHERE serie = ?
                    AND tipo = 'SALIDA'
                ), 0
            )
            ORDER BY id DESC
            LIMIT 1
        """, (serie, serie))

        resultado = cursor.fetchone()

        if resultado:

            equipo_actual = resultado[0]

            representante_actual = resultado[1]

            foto_actual = resultado[2]

            equipo_encontrado = True

            st.success(
                f"Equipo encontrado: {equipo_actual}"
            )

            st.write(
                f"**Representante:** "
                f"{representante_actual}"
            )

        else:

            st.warning(
                "No se encontró un equipo dentro "
                "de la clínica con esa serie."
            )


    # =====================================================
    # FIRMA
    # =====================================================

    st.subheader("Firma")

    canvas = st_canvas(
        fill_color="rgba(255,255,255,0)",
        stroke_width=3,
        stroke_color="#000000",
        background_color="#FFFFFF",
        height=250,
        width=600,
        drawing_mode="freedraw",
        key="firma_salida"
    )


    # =====================================================
    # BOTÓN REGISTRAR SALIDA
    # =====================================================

    if st.button(
        "Registrar salida",
        use_container_width=True
    ):

        if not serie:

            st.error(
                "Ingrese el número de serie."
            )

        elif not equipo_encontrado:

            st.error(
                "El equipo no se encuentra registrado "
                "dentro de la clínica."
            )

        elif not entrega:

            st.error(
                "Ingrese el nombre de quien entrega."
            )

        elif not recibe:

            st.error(
                "Ingrese el nombre de quien recibe."
            )

        elif not documento:

            st.error(
                "Ingrese el número de documento."
            )

        elif canvas.image_data is None:

            st.error(
                "Debe realizar la firma."
            )

        else:

            firma = obtener_firma(canvas)

            guardar_movimiento(
                "SALIDA",
                representante_actual,
                equipo_actual,
                serie,
                recibe,
                entrega,
                documento,
                firma,
                foto_actual
            )

            st.success(
                f"El equipo {equipo_actual} "
                f"(serie {serie}) fue retirado correctamente."
            )


# =========================================================
# HISTORIAL
# =========================================================

elif opcion == "Historial":

    st.header("Historial de movimientos")

    cursor.execute("""
        SELECT
            id,
            fecha,
            tipo,
            equipo,
            serie,
            representante,
            nombre_recibe,
            nombre_entrega,
            firma,
            foto
        FROM movimientos
        ORDER BY id DESC
    """)

    registros = cursor.fetchall()


    if registros:

        for registro in registros:

            (
                id_movimiento,
                fecha,
                tipo,
                equipo,
                serie,
                representante,
                recibe,
                entrega,
                firma,
                foto
            ) = registro

            with st.expander(
                f"{tipo} | {equipo} | {serie}"
            ):

                st.write(
                    f"**Fecha:** {fecha}"
                )

                st.write(
                    f"**Representante:** "
                    f"{representante}"
                )

                st.write(
                    f"**Equipo:** {equipo}"
                )

                st.write(
                    f"**Serie:** {serie}"
                )

                st.write(
                    f"**Recibe:** {recibe}"
                )

                st.write(
                    f"**Entrega:** {entrega}"
                )

                if foto:
                    st.write("**Foto del equipo:**")
                    st.image(foto, width=180)

                if firma:
                    st.write("**Firma:**")
                    st.image(firma, width=180)

                if st.button(
                    "Eliminar registro",
                    key=f"eliminar_{id_movimiento}",
                    use_container_width=True
                ):

                    eliminar_movimiento(
                        id_movimiento
                    )

                    st.rerun()


    else:

        st.info(
            "Todavía no existen movimientos registrados."
        )