import os
import re
from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.utils import secure_filename
import psycopg2
import cloudinary
import cloudinary.uploader

cloudinary.config(
    cloud_name="mq4nofbd",
    api_key="742332246719442",
    api_secret="G_tkal-OerfFrlKccxvuYs6Q4Sg"
)

app = Flask(__name__)
app.secret_key = 'padelperez2026'

@app.template_filter('precio_efectivo')
def precio_efectivo(precio_str, descuento):
    if descuento is None:
        return None
    try:
        desc_int = int(descuento)
    except (TypeError, ValueError):
        return None
    if desc_int <= 0:
        return None
    digitos = re.sub(r'\D', '', str(precio_str))
    if not digitos:
        return None
    valor = int(digitos) * (1 - desc_int / 100)
    valor = round(valor / 500) * 500
    return f"${valor:,.0f}".replace(",", ".")

def obtener_conexion():
    DATABASE_URL = os.environ.get("DATABASE_URL")
    if DATABASE_URL:
        return psycopg2.connect(DATABASE_URL)
    else:
        return psycopg2.connect(dbname="padel_db", user="postgres", password="Luciano7#", host="localhost", port="5432")

@app.route('/')
def inicio():
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("SELECT nombre, categorias, fecha, precio, premios FROM torneos WHERE estado = 'Activo' OR estado IS NULL ORDER BY id DESC")
    torneos_guardados = cursor.fetchall()
    cursor.execute("SELECT id, nombre, imagen FROM sponsors ORDER BY id ASC")
    sponsors_guardados = cursor.fetchall()
    conexion.close()
    return render_template('index.html', torneos=torneos_guardados, sponsors=sponsors_guardados)

@app.route('/salon_fama')
def salon_fama():
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("SELECT nombre, categorias, fecha, campeones, subcampeones FROM torneos WHERE estado = 'Finalizado' ORDER BY id DESC")
    torneos_finalizados = cursor.fetchall()
    conexion.close()
    return render_template('salon_fama.html', torneos=torneos_finalizados)

@app.route('/ligas')
def pagina_ligas():
    # LIGAS lee de los torneos en curso (equipos_liga)
    conexion = obtener_conexion()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT j1_nombre, j1_apellido, j2_nombre, j2_apellido, puntos, categoria, rama
        FROM equipos_liga
    """)
    equipos = cursor.fetchall()

    ranking_c = {}
    ranking_d = {}

    for j1_nombre, j1_apellido, j2_nombre, j2_apellido, puntos, categoria, rama in equipos:
        if rama == 'Mixta':
            jugadores = [
                (j1_nombre, j1_apellido, 'Caballeros'),
                (j2_nombre, j2_apellido, 'Damas'),
            ]
        else:
            jugadores = [
                (j1_nombre, j1_apellido, rama),
                (j2_nombre, j2_apellido, rama),
            ]

        for nombre, apellido, rama_por_defecto in jugadores:
            if not nombre or not nombre.strip():
                continue

            rama_real = rama_por_defecto
            cat_real = categoria
            apellido_str = apellido or ''
            ap_limpio = apellido_str.strip()

            match = re.search(r'\((.*?)\)', apellido_str)
            if match:
                contenido = match.group(1).strip()
                ap_limpio = re.sub(r'\s*\(.*?\)\s*', '', apellido_str).strip()

                match_damas = re.match(r'^damas(?:\s+(.*))?$', contenido, re.IGNORECASE)
                match_caballeros = re.match(r'^caballeros(?:\s+(.*))?$', contenido, re.IGNORECASE)

                if match_damas:
                    rama_real = 'Damas'
                    if match_damas.group(1) and match_damas.group(1).strip():
                        cat_real = match_damas.group(1).strip()
                elif match_caballeros:
                    rama_real = 'Caballeros'
                    if match_caballeros.group(1) and match_caballeros.group(1).strip():
                        cat_real = match_caballeros.group(1).strip()
                elif contenido:
                    cat_real = contenido

            clave = (nombre.strip(), ap_limpio, cat_real)
            if rama_real == 'Caballeros':
                ranking_c[clave] = ranking_c.get(clave, 0) + puntos
            elif rama_real == 'Damas':
                ranking_d[clave] = ranking_d.get(clave, 0) + puntos

    ranking_caballeros = [(k[0], k[1], v, k[2]) for k, v in ranking_c.items()]
    ranking_caballeros.sort(key=lambda x: (x[3], -x[2]))

    ranking_damas = [(k[0], k[1], v, k[2]) for k, v in ranking_d.items()]
    ranking_damas.sort(key=lambda x: (x[3], -x[2]))

    conexion.close()
    return render_template('ligas.html', ranking_cab=ranking_caballeros, ranking_dam=ranking_damas)

@app.route('/rankings')
def pagina_rankings():
    # RANKINGS lee EXCLUSIVAMENTE del Libro Mayor Histórico (rankings)
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    
    cursor.execute("SELECT nombre, apellido, categoria, puntos, rama FROM rankings")
    datos_ranking = cursor.fetchall()
    
    ranking_c = {}
    ranking_d = {}
    
    for nombre, apellido, categoria, puntos, rama in datos_ranking:
        if not nombre: continue
        nom_limpio = nombre.strip()
        ap_limpio = apellido.strip()
        cat = categoria.strip()
        clave = (nom_limpio, ap_limpio, cat)
        if rama == 'Caballeros':
            ranking_c[clave] = ranking_c.get(clave, 0) + puntos
        elif rama == 'Damas':
            ranking_d[clave] = ranking_d.get(clave, 0) + puntos

    ranking_caballeros = [ (k[0], k[1], v, k[2]) for k, v in ranking_c.items() ]
    ranking_caballeros.sort(key=lambda x: (x[3], -x[2]))

    ranking_damas = [ (k[0], k[1], v, k[2]) for k, v in ranking_d.items() ]
    ranking_damas.sort(key=lambda x: (x[3], -x[2]))
    
    conexion.close()
    return render_template('rankings.html', ranking_cab=ranking_caballeros, ranking_dam=ranking_damas)

@app.route('/mixta')
def liga_mixta():
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("SELECT categoria, j1_nombre, j1_apellido, j2_nombre, j2_apellido, puntos, pj, nota_reemplazo FROM equipos_liga WHERE rama = 'Mixta' ORDER BY categoria, puntos DESC")
    equipos_guardados = cursor.fetchall()
    cursor.execute("""
        SELECT p.categoria, p.fase, 
               e1.j1_nombre, e1.j1_apellido, e1.j2_nombre, e1.j2_apellido,
               e2.j1_nombre, e2.j1_apellido, e2.j2_nombre, e2.j2_apellido,
               p.resultado, p.e1_historico, p.e2_historico 
        FROM partidos_liga p
        JOIN equipos_liga e1 ON p.equipo1_id = e1.id
        JOIN equipos_liga e2 ON p.equipo2_id = e2.id
        WHERE p.rama = 'Mixta' ORDER BY p.id DESC
    """)
    partidos_guardados = cursor.fetchall()
    conexion.close()
    return render_template('liga_detalle.html', titulo="Liga Mixta", equipos=equipos_guardados, partidos=partidos_guardados)

@app.route('/tienda')
def pagina_tienda():
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("SELECT id, categoria, genero, producto, talle, precio, imagen, COALESCE(descuento_efectivo, 0) FROM tienda ORDER BY id DESC")
    tienda_guardada = cursor.fetchall()
    conexion.close()
    return render_template('tienda.html', tienda=tienda_guardada)

@app.route('/reglamento')
def pagina_reglamento():
    return render_template('reglamento.html')

@app.route('/caballeros')
def liga_caballeros():
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("SELECT categoria, j1_nombre, j1_apellido, j2_nombre, j2_apellido, puntos, pj, nota_reemplazo FROM equipos_liga WHERE rama = 'Caballeros' ORDER BY categoria, puntos DESC")
    equipos_guardados = cursor.fetchall()
    cursor.execute("""
        SELECT p.categoria, p.fase, 
               e1.j1_nombre, e1.j1_apellido, e1.j2_nombre, e1.j2_apellido,
               e2.j1_nombre, e2.j1_apellido, e2.j2_nombre, e2.j2_apellido,
               p.resultado, p.e1_historico, p.e2_historico 
        FROM partidos_liga p
        JOIN equipos_liga e1 ON p.equipo1_id = e1.id
        JOIN equipos_liga e2 ON p.equipo2_id = e2.id
        WHERE p.rama = 'Caballeros' ORDER BY p.id DESC
    """)
    partidos_guardados = cursor.fetchall()
    conexion.close()
    return render_template('liga_detalle.html', titulo="Liga Caballeros", equipos=equipos_guardados, partidos=partidos_guardados)

@app.route('/damas')
def liga_damas():
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("SELECT categoria, j1_nombre, j1_apellido, j2_nombre, j2_apellido, puntos, pj, nota_reemplazo FROM equipos_liga WHERE rama = 'Damas' ORDER BY categoria, puntos DESC")
    equipos_guardados = cursor.fetchall()
    cursor.execute("""
        SELECT p.categoria, p.fase, 
               e1.j1_nombre, e1.j1_apellido, e1.j2_nombre, e1.j2_apellido,
               e2.j1_nombre, e2.j1_apellido, e2.j2_nombre, e2.j2_apellido,
               p.resultado, p.e1_historico, p.e2_historico 
        FROM partidos_liga p
        JOIN equipos_liga e1 ON p.equipo1_id = e1.id
        JOIN equipos_liga e2 ON p.equipo2_id = e2.id
        WHERE p.rama = 'Damas' ORDER BY p.id DESC
    """)
    partidos_guardados = cursor.fetchall()
    conexion.close()
    return render_template('liga_detalle.html', titulo="Liga Damas", equipos=equipos_guardados, partidos=partidos_guardados)

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        usuario = request.form['usuario']
        clave = request.form['clave']
        if usuario == 'tincho' and clave == 'padel2026':
            session['admin_logueado'] = True
            return redirect(url_for('panel_admin'))
        else:
            error = 'Credenciales incorrectas'
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.pop('admin_logueado', None)
    return redirect(url_for('inicio'))

@app.route('/admin', methods=['GET', 'POST'])
def panel_admin():
    if not session.get('admin_logueado'):
        return redirect(url_for('login'))
        
    conexion = obtener_conexion()
    cursor = conexion.cursor()

    if request.method == 'POST':
        accion = request.form.get('accion')

        if accion == 'nuevo_torneo':
            cursor.execute("INSERT INTO torneos (nombre, categorias, fecha, precio, premios) VALUES (%s, %s, %s, %s, %s)",
                (request.form.get('nombre', ''), request.form.get('categorias', ''), request.form.get('fecha', ''), request.form.get('precio', ''), request.form.get('premios', '')))
        
        elif accion == 'nuevo_producto':
            categoria = request.form.get('categoria', '')
            genero = request.form.get('genero', '')
            producto = request.form.get('producto', '')
            talle = request.form.get('talle', '')
            precio_prod = request.form.get('precio_prod', '')
            descuento_efectivo = int(request.form.get('descuento_efectivo') or 0)
            foto = request.files.get('imagen')
            
            url_foto = 'https://res.cloudinary.com/demo/image/upload/v1312461204/sample.jpg'
            if foto and foto.filename != '':
                respuesta = cloudinary.uploader.upload(foto)
                url_foto = respuesta.get('secure_url')
                
            cursor.execute("INSERT INTO tienda (categoria, genero, producto, talle, precio, imagen, descuento_efectivo) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (categoria, genero, producto, talle, precio_prod, url_foto, descuento_efectivo))
        
        elif accion == 'nuevo_equipo':
            cursor.execute("INSERT INTO equipos_liga (rama, categoria, j1_nombre, j1_apellido, j2_nombre, j2_apellido) VALUES (%s, %s, %s, %s, %s, %s)",
                (request.form.get('rama', ''), request.form.get('categoria', ''), request.form.get('j1_nombre', ''), request.form.get('j1_apellido', ''), request.form.get('j2_nombre', ''), request.form.get('j2_apellido', '')))
        
        elif accion == 'nuevo_partido':
            rama = request.form.get('rama', '')
            categoria = request.form.get('categoria', '')
            fase = request.form.get('fase', '')
            equipo1 = request.form.get('equipo1', '')
            equipo2 = request.form.get('equipo2', '')
            
            if equipo2 == "0":
                equipo2 = equipo1
                resultado_estado = "Fecha Libre"
            else:
                resultado_estado = "Pendiente"
                
            cursor.execute("INSERT INTO partidos_liga (rama, categoria, fase, equipo1_id, equipo2_id, resultado) VALUES (%s, %s, %s, %s, %s, %s)",
                (rama, categoria, fase, equipo1, equipo2, resultado_estado))
            
        elif accion == 'nuevo_sponsor':
            nombre = request.form.get('nombre', '')
            foto = request.files.get('imagen')
            
            url_foto = 'https://res.cloudinary.com/demo/image/upload/v1312461204/sample.jpg'
            if foto and foto.filename != '':
                respuesta = cloudinary.uploader.upload(foto)
                url_foto = respuesta.get('secure_url')
                
            cursor.execute("INSERT INTO sponsors (nombre, imagen) VALUES (%s, %s)", (nombre, url_foto))

        elif accion == 'finalizar_torneo':
            id_torneo = request.form.get('id_torneo')
            campeones = request.form.get('campeones', '')
            subcampeones = request.form.get('subcampeones', '')
            
            pts_campeones = request.form.get('pts_campeones', 0)
            pts_subcampeones = request.form.get('pts_subcampeones', 0)
            equipo_campeon = request.form.get('equipo_campeon', '')
            equipo_subcampeon = request.form.get('equipo_subcampeon', '')
            
            cursor.execute("UPDATE torneos SET estado = 'Finalizado', campeones = %s, subcampeones = %s WHERE id = %s",
                           (campeones, subcampeones, id_torneo))
            
            if equipo_campeon != "":
                cursor.execute("UPDATE equipos_liga SET puntos = puntos + %s WHERE id = %s", (pts_campeones, equipo_campeon))
                
            if equipo_subcampeon != "":
                cursor.execute("UPDATE equipos_liga SET puntos = puntos + %s WHERE id = %s", (pts_subcampeones, equipo_subcampeon))

        elif accion == 'nuevo_puntaje':
            nombre = request.form.get('nombre', '')
            apellido = request.form.get('apellido', '')
            rama = request.form.get('rama', '')
            categoria = request.form.get('categoria', '')
            puntos = request.form.get('puntos', 0)
            motivo = request.form.get('motivo', '')
            
            cursor.execute("INSERT INTO rankings (nombre, apellido, rama, categoria, puntos, motivo) VALUES (%s, %s, %s, %s, %s, %s)",
                           (nombre, apellido, rama, categoria, puntos, motivo))
                
        conexion.commit()
        return redirect(url_for('panel_admin'))

    cursor.execute("SELECT id, nombre, fecha, estado, campeones, subcampeones FROM torneos ORDER BY id DESC")
    torneos_guardados = cursor.fetchall()
    cursor.execute("SELECT id, categoria, genero, producto, talle, precio, imagen, COALESCE(descuento_efectivo, 0) FROM tienda ORDER BY id DESC")
    tienda_guardada = cursor.fetchall()
    cursor.execute("SELECT id, rama, categoria, j1_nombre, j1_apellido, j2_nombre, j2_apellido, puntos, pj FROM equipos_liga ORDER BY rama, categoria")
    equipos_guardados = cursor.fetchall()
    cursor.execute("SELECT id, nombre, imagen FROM sponsors ORDER BY id ASC")
    sponsors_guardados = cursor.fetchall()
    cursor.execute("""
        SELECT p.id, p.rama, p.categoria, p.fase, 
               e1.j1_apellido, e1.j2_apellido, 
               e2.j1_apellido, e2.j2_apellido, 
               p.resultado 
        FROM partidos_liga p
        JOIN equipos_liga e1 ON p.equipo1_id = e1.id
        JOIN equipos_liga e2 ON p.equipo2_id = e2.id
        ORDER BY p.id DESC
    """)
    partidos_guardados = cursor.fetchall()
    cursor.execute("SELECT id, nombre, apellido, rama, categoria, puntos, motivo, fecha FROM rankings ORDER BY id DESC")
    rankings_guardados = cursor.fetchall()

    conexion.close()
    return render_template('admin.html', torneos=torneos_guardados, tienda=tienda_guardada, equipos=equipos_guardados, partidos=partidos_guardados, sponsors=sponsors_guardados, rankings=rankings_guardados)
   
@app.route('/actualizar_resultado', methods=['POST'])
def actualizar_resultado():
    id_partido = request.form.get('id_partido')
    ganador = request.form.get('ganador')
    cant_sets = request.form.get('cant_sets')
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("SELECT equipo1_id, equipo2_id, resultado FROM partidos_liga WHERE id = %s", (id_partido,))
    partido = cursor.fetchone()
    if partido and partido[2] == 'Pendiente':
        e1_id = partido[0]
        e2_id = partido[1]
        cursor.execute("UPDATE partidos_liga SET resultado = %s WHERE id = %s", (request.form.get('resultado_texto', ''), id_partido))
        pts_eq1, pts_eq2 = 0, 0
        if ganador == 'equipo1':
            pts_eq1 = 3
            pts_eq2 = 1 if cant_sets == '3' else 0
        elif ganador == 'equipo2':
            pts_eq2 = 3
            pts_eq1 = 1 if cant_sets == '3' else 0
        elif ganador == 'empate':
            pts_eq1 = 1
            pts_eq2 = 1
        cursor.execute("UPDATE equipos_liga SET puntos = puntos + %s, pj = pj + 1 WHERE id = %s", (pts_eq1, e1_id))
        cursor.execute("UPDATE equipos_liga SET puntos = puntos + %s, pj = pj + 1 WHERE id = %s", (pts_eq2, e2_id))
    conexion.commit()
    conexion.close()
    return redirect(url_for('panel_admin'))

@app.route('/generar_semis', methods=['POST'])
def generar_semis():
    rama = request.form.get('rama')
    categoria = request.form.get('categoria')
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("SELECT id FROM equipos_liga WHERE rama = %s AND categoria = %s ORDER BY puntos DESC LIMIT 4", (rama, categoria))
    top4 = cursor.fetchall()
    if len(top4) >= 4:
        cursor.execute("INSERT INTO partidos_liga (rama, categoria, fase, equipo1_id, equipo2_id) VALUES (%s, %s, 'Semifinal 1', %s, %s)", (rama, categoria, top4[0][0], top4[3][0]))
        cursor.execute("INSERT INTO partidos_liga (rama, categoria, fase, equipo1_id, equipo2_id) VALUES (%s, %s, 'Semifinal 2', %s, %s)", (rama, categoria, top4[1][0], top4[2][0]))
    conexion.commit()
    conexion.close()
    return redirect(url_for('panel_admin'))

@app.route('/eliminar/<int:id_torneo>')
def eliminar_torneo(id_torneo):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("DELETE FROM torneos WHERE id = %s", (id_torneo,))
    conexion.commit()
    conexion.close()
    return redirect(url_for('panel_admin'))

@app.route('/eliminar_producto/<int:id_producto>')
def eliminar_producto(id_producto):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("DELETE FROM tienda WHERE id = %s", (id_producto,))
    conexion.commit()
    conexion.close()
    return redirect(url_for('panel_admin'))

@app.route('/eliminar_equipo/<int:id_equipo>')
def eliminar_equipo(id_equipo):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("DELETE FROM equipos_liga WHERE id = %s", (id_equipo,))
    conexion.commit()
    conexion.close()
    return redirect(url_for('panel_admin'))

@app.route('/eliminar_partido/<int:id_partido>')
def eliminar_partido(id_partido):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("DELETE FROM partidos_liga WHERE id = %s", (id_partido,))
    conexion.commit()
    conexion.close()
    return redirect(url_for('panel_admin'))

@app.route('/eliminar_sponsor/<int:id_sponsor>')
def eliminar_sponsor(id_sponsor):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("DELETE FROM sponsors WHERE id = %s", (id_sponsor,))
    conexion.commit()
    conexion.close()
    return redirect(url_for('panel_admin'))

@app.route('/eliminar_puntaje/<int:id_puntaje>')
def eliminar_puntaje(id_puntaje):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("DELETE FROM rankings WHERE id = %s", (id_puntaje,))
    conexion.commit()
    conexion.close()
    return redirect(url_for('panel_admin'))

def inicializar_base_datos():
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor()
        cursor.execute('''CREATE TABLE IF NOT EXISTS torneos (id SERIAL PRIMARY KEY, nombre VARCHAR(100), categorias VARCHAR(100), fecha VARCHAR(100), precio VARCHAR(100), premios VARCHAR(100), estado VARCHAR(20) DEFAULT 'Activo', campeones VARCHAR(100) DEFAULT '', subcampeones VARCHAR(100) DEFAULT '')''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS rankings (id SERIAL PRIMARY KEY, nombre VARCHAR(50), apellido VARCHAR(50), rama VARCHAR(50), categoria VARCHAR(50), puntos INTEGER, motivo VARCHAR(150), fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS tienda (id SERIAL PRIMARY KEY, categoria VARCHAR(50), genero VARCHAR(50), producto VARCHAR(100), talle VARCHAR(50), precio VARCHAR(50), imagen VARCHAR(255), descuento_efectivo INTEGER DEFAULT 0)''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS equipos_liga (id SERIAL PRIMARY KEY, rama VARCHAR(50), categoria VARCHAR(50), j1_nombre VARCHAR(50), j1_apellido VARCHAR(50), j2_nombre VARCHAR(50), j2_apellido VARCHAR(50), puntos INTEGER DEFAULT 0, pj INTEGER DEFAULT 0)''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS partidos_liga (id SERIAL PRIMARY KEY, rama VARCHAR(50), categoria VARCHAR(50), fase VARCHAR(50), equipo1_id INTEGER REFERENCES equipos_liga(id) ON DELETE CASCADE, equipo2_id INTEGER REFERENCES equipos_liga(id) ON DELETE CASCADE, resultado VARCHAR(100) DEFAULT 'Pendiente')''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS sponsors (id SERIAL PRIMARY KEY, nombre VARCHAR(100), imagen VARCHAR(255))''')
        cursor.execute("ALTER TABLE partidos_liga ADD COLUMN IF NOT EXISTS e1_historico VARCHAR(150);")
        cursor.execute("ALTER TABLE partidos_liga ADD COLUMN IF NOT EXISTS e2_historico VARCHAR(150);")
        cursor.execute("ALTER TABLE equipos_liga ADD COLUMN IF NOT EXISTS nota_reemplazo VARCHAR(150);")
        cursor.execute("ALTER TABLE tienda ADD COLUMN IF NOT EXISTS descuento_efectivo INTEGER DEFAULT 0;")
        conexion.commit()
        conexion.close()
    except Exception as e:
        print("Aviso de conexión a base de datos:", e)

@app.route('/editar_equipo', methods=['POST'])
def editar_equipo():
    if not session.get('admin_logueado'):
        return redirect(url_for('login'))

    id_equipo = request.form.get('id_equipo')
    j1_nombre = request.form.get('j1_nombre', '')
    j1_apellido = request.form.get('j1_apellido', '')
    j2_nombre = request.form.get('j2_nombre', '')
    j2_apellido = request.form.get('j2_apellido', '')
    es_reemplazo = request.form.get('es_reemplazo')

    conexion = obtener_conexion()
    cursor = conexion.cursor()

    if es_reemplazo:
        cursor.execute(
            "SELECT j1_nombre, j1_apellido, j2_nombre, j2_apellido FROM equipos_liga WHERE id = %s",
            (id_equipo,)
        )
        anterior = cursor.fetchone()
        if anterior:
            v_j1_nom = anterior[0] or ''
            v_j1_ap = anterior[1] or ''
            v_j2_nom = anterior[2] or ''
            v_j2_ap = anterior[3] or ''
            nombres_anteriores = f"{v_j1_nom} {v_j1_ap} / {v_j2_nom} {v_j2_ap}"
            cursor.execute(
                "UPDATE partidos_liga SET e1_historico = %s WHERE equipo1_id = %s AND resultado != 'Pendiente' AND e1_historico IS NULL",
                (nombres_anteriores, id_equipo)
            )
            cursor.execute(
                "UPDATE partidos_liga SET e2_historico = %s WHERE equipo2_id = %s AND resultado != 'Pendiente' AND e2_historico IS NULL",
                (nombres_anteriores, id_equipo)
            )
            nota = f"En reemplazo de {v_j1_ap.upper()} / {v_j2_ap.upper()}"
            cursor.execute(
                "UPDATE equipos_liga SET nota_reemplazo = %s WHERE id = %s",
                (nota, id_equipo)
            )

    cursor.execute(
        "UPDATE equipos_liga SET j1_nombre = %s, j1_apellido = %s, j2_nombre = %s, j2_apellido = %s WHERE id = %s",
        (j1_nombre, j1_apellido, j2_nombre, j2_apellido, id_equipo)
    )

    conexion.commit()
    conexion.close()
    return redirect(url_for('panel_admin'))

@app.route('/editar_producto', methods=['POST'])
def editar_producto():
    if not session.get('admin_logueado'):
        return redirect(url_for('login'))
        
    id_producto = request.form.get('id_producto')
    producto = request.form.get('producto')
    talle = request.form.get('talle')
    precio_prod = request.form.get('precio_prod')
    descuento_efectivo = int(request.form.get('descuento_efectivo') or 0)
    foto = request.files.get('imagen')
    
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    
    if foto and foto.filename != '':
        import cloudinary.uploader
        respuesta = cloudinary.uploader.upload(foto)
        url_foto = respuesta.get('secure_url')
        cursor.execute("UPDATE tienda SET producto = %s, talle = %s, precio = %s, imagen = %s, descuento_efectivo = %s WHERE id = %s",
            (producto, talle, precio_prod, url_foto, descuento_efectivo, id_producto))
    else:
        cursor.execute("UPDATE tienda SET producto = %s, talle = %s, precio = %s, descuento_efectivo = %s WHERE id = %s",
            (producto, talle, precio_prod, descuento_efectivo, id_producto))
        
    conexion.commit()
    conexion.close()
    return redirect(url_for('panel_admin'))

inicializar_base_datos()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)