from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime
import pandas as pd
import io
import mysql.connector
import os



# -----------------------------
# FUNCIONES AUXILIARES
# -----------------------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS



# -----------------------------
#  DECORADOR DE LOGIN
# -----------------------------
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('❌ Debes iniciar sesión', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated




# -----------------------------
#  CONFIGURACIÓN GENERAL
# -----------------------------

app = Flask(__name__)
app.secret_key = 'clave_secreta_segura'

# 🔧 Configuración de la base de datos MySQL
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+mysqlconnector://root:Diego10_@localhost/crud'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# 📂 Configuración de subida de imágenes
# 📂 Configuración de subida de imágenes
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER


db = SQLAlchemy(app)

# -----------------------------
#  FUNCIONES AUXILIARES
# -----------------------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# -----------------------------
#  MODELOS
# -----------------------------
class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombres = db.Column(db.String(100), nullable=False)
    dni = db.Column(db.String(8), unique=True, nullable=False)
    telefono = db.Column(db.String(15))
    correo = db.Column(db.String(120), unique=True)
    password = db.Column(db.String(255), nullable=False)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password, password)

    def __repr__(self):
        return f'<Usuario {self.nombres}>'


class Articulo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.String(255))
    talla = db.Column(db.String(10))
    color = db.Column(db.String(50))
    precio = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, default=0)
    imagen = db.Column(db.String(255))
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Articulo {self.nombre}>'
    

class Venta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    articulo_id = db.Column(db.Integer, db.ForeignKey('articulo.id'), nullable=False)
    cantidad = db.Column(db.Integer, nullable=False)
    total = db.Column(db.Float, nullable=False)
    fecha_venta = db.Column(db.DateTime, default=datetime.utcnow)

    articulo_rel = db.relationship('Articulo', backref='ventas')

    def __repr__(self):
        return f'<Venta {self.id} - {self.articulo_rel.nombre}>'


# Crear las tablas automáticamente
with app.app_context():
    db.create_all()


# -----------------------------
#  RUTAS
# -----------------------------


@app.route("/", methods=["GET", "POST"])
def login():
    # Si ya hay una sesión activa, ir directo al index
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        correo = request.form['correo']
        password = request.form['password']

        usuario = Usuario.query.filter_by(correo=correo).first()

        if usuario and usuario.check_password(password):
            session['user_id'] = usuario.id
            session['nombre'] = usuario.nombres
            flash(f'✅ Bienvenido {usuario.nombres}', 'success')
            return redirect(url_for('index'))
        else:
            flash('❌ Correo o contraseña incorrecta', 'danger')

    return render_template('login.html')


@app.route('/usuario', methods=['GET', 'POST'])
def usuarios():
    if request.method == 'POST':
        nombres = request.form['nombres']
        dni = request.form['dni']
        telefono = request.form['telefono']
        correo = request.form['correo']

        nuevo_usuario = Usuario(
            nombres=nombres,
            dni=dni,
            telefono=telefono,
            correo=correo
        )

        nuevo_usuario.set_password("12345678")  # contraseña inicial


        db.session.add(nuevo_usuario)
        db.session.commit()
        flash('✅ Usuario registrado correctamente', 'success')
        return redirect(url_for('usuarios'))

    usuarios = Usuario.query.order_by(Usuario.fecha_creacion.desc()).all()
    return render_template('usuarios.html', usuarios=usuarios)



@app.route('/inventario', methods=['GET', 'POST'])
def inventario():
    if request.method == 'POST':
        nombre = request.form['nombre']
        descripcion = request.form['descripcion']
        talla = request.form['talla']
        color = request.form['color']
        precio = request.form['precio']
        stock = request.form['stock']
        imagen_file = request.files.get('imagen')

        imagen_path = None
        if imagen_file and allowed_file(imagen_file.filename):
            filename = secure_filename(imagen_file.filename)
            imagen_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            imagen_file.save(imagen_path)
            imagen_path = f'uploads/{filename}'  # Ruta relativa para HTML

        nuevo_articulo = Articulo(
            nombre=nombre,
            descripcion=descripcion,
            talla=talla,
            color=color,
            precio=float(precio),
            stock=int(stock),
            imagen=imagen_path
        )
        db.session.add(nuevo_articulo)
        db.session.commit()

        flash('✅ Artículo registrado correctamente con imagen', 'success')
        return redirect(url_for('inventario'))

    articulos = Articulo.query.order_by(Articulo.fecha_registro.desc()).all()
    return render_template('inventario.html', articulos=articulos)


@app.route('/reportes')
def reportes():
    return render_template('reportes.html')



@app.route('/ventas', methods=['GET', 'POST'])
@login_required
def ventas():
    articulos = Articulo.query.order_by(Articulo.nombre).all()
    ventas_list = Venta.query.order_by(Venta.fecha_venta.desc()).all()

    if request.method == 'POST':
        articulo_id = int(request.form['articulo_id'])
        cantidad = int(request.form['cantidad'])

        articulo = Articulo.query.get_or_404(articulo_id)

        if cantidad > articulo.stock:
            flash(f'❌ No hay suficiente stock para "{articulo.nombre}". Stock actual: {articulo.stock}', 'danger')
            return redirect(url_for('ventas'))

        total = articulo.precio * cantidad

        nueva_venta = Venta(
            articulo_id=articulo.id,
            cantidad=cantidad,
            total=total
        )

        # Reducir stock
        articulo.stock -= cantidad

        db.session.add(nueva_venta)
        db.session.commit()

        flash(f'✅ Venta registrada: {cantidad} x {articulo.nombre} (Total: S/{total})', 'success')
        return redirect(url_for('ventas'))

    # Para mostrar el nombre del artículo en la tabla
    ventas_data = [{
    'id': v.id,
    'articulo': v.articulo_rel.nombre if v.articulo_rel else 'Artículo eliminado',
    'talla': v.articulo_rel.talla if v.articulo_rel else '-',
    'color': v.articulo_rel.color if v.articulo_rel else '-',
    'imagen': v.articulo_rel.imagen if v.articulo_rel and v.articulo_rel.imagen else None,
    'cantidad': v.cantidad,
    'total': v.total,
    'fecha_venta': v.fecha_venta.strftime('%Y-%m-%d %H:%M:%S')
    } for v in ventas_list]



    return render_template('ventas.html', articulos=articulos, ventas=ventas_data)



@app.route('/index', methods=['GET', 'POST'])
@login_required
def index():
    # Validar que exista una sesión activa manualmente (si no usas flask_login)
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    nombre_usuario = session.get('nombre', 'Usuario')
    return render_template('index.html', usuario=nombre_usuario)


@app.route('/logout')
def logout():
    session.pop('user_id', None)  # Elimina la sesión del usuario
    flash('✅ Has cerrado sesión correctamente', 'success')
    return redirect(url_for('login'))



@app.route('/cambiar_password', methods=['GET', 'POST'])
@login_required
def cambiar_password():
    
    usuario = Usuario.query.get(session['user_id'])

    if request.method == 'POST':
        password_actual = request.form['password_actual']
        nueva_password = request.form['nueva_password']
        confirmar_password = request.form['confirmar_password']

        if not usuario.check_password(password_actual):
            flash('❌ La contraseña actual es incorrecta', 'danger')
            return redirect(url_for('cambiar_password'))

        if nueva_password != confirmar_password:
            flash('❌ Las contraseñas no coinciden', 'danger')
            return redirect(url_for('cambiar_password'))

        usuario.set_password(nueva_password)
        db.session.commit()
        flash('✅ Contraseña actualizada correctamente', 'success')
        return redirect(url_for('index'))

    print("✅ Llega hasta el final, va a renderizar plantilla...")

    return render_template('cambiar_password.html')




# -----------------------------
#  CONEXIÓN MANUAL (para reportes)
# -----------------------------

def get_connection():
    return mysql.connector.connect(
        host="127.0.0.1",
        user="root",
        password="Diego10_",
        database="crud"
    )


# -----------------------------
#  DESCARGA DE REPORTES
# -----------------------------
@app.route('/descargar', methods=['POST'])
def descargar():
    tipo = request.form['tipo']
    conn = get_connection()

    if tipo == 'consulta1':
        query = "SELECT * FROM articulo"
    elif tipo == 'consulta2':
        query = "SELECT * FROM venta"
    elif tipo == 'consulta3':
        query = "SELECT * FROM usuario"
    else:
        return "Tipo de consulta no válido", 400

    df = pd.read_sql(query, conn)
    conn.close()

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    output.seek(0)

    return send_file(output, download_name=f"{tipo}.xlsx", as_attachment=True)


# -----------------------------
#  MAIN
# -----------------------------
if __name__ == '__main__':
    app.run(debug=True)
