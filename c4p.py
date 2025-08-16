import streamlit as st
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import os
import json

# --- CONFIGURACIÓN DE LA APLICACIÓN ---
# Por favor, configura estas variables.
# Usamos Streamlit secrets para almacenar credenciales
ADMIN_EMAIL = "gtrujillo@noria.mx"
ADMIN_PASSWORD = "Gtrujillo12"

# Mapeo de niveles de estudio a puntajes
EDUCATION_SCORES = {
    "Doctorado": 3,
    "Maestría": 2,
    "Licenciatura": 1,
    "Otro": 0
}

# --- CONEXIÓN CON GOOGLE SHEETS ---
def get_sheets_client():
    """Conecta a Google Sheets usando las credenciales del archivo JSON."""
    try:
        creds = ServiceAccountCredentials.from_json_keyfile_dict(
            st.secrets["gcp_service_account"],
            ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
        )
        return gspread.authorize(creds)
    except Exception as e:
        st.error(f"Error al conectar con Google Sheets: {e}")
        st.stop()
        
CLIENT = get_sheets_client()
AUTH_SHEET = CLIENT.open('Call-for-papers').sheet1
DATA_SHEET = CLIENT.open('Call-for-papers').worksheet('Hoja2')

# --- FUNCIONES DE LÓGICA DE NEGOCIO ---
def calculate_score(study_level):
    return EDUCATION_SCORES.get(study_level, 0)

# --- VISTAS DE STREAMLIT ---
def auth_page():
    st.title("Iniciar Sesión / Registrar")

    with st.form(key='auth_form'):
        email = st.text_input("Correo Electrónico")
        password = st.text_input("Contraseña", type="password")
        
        col1, col2 = st.columns(2)
        with col1:
            login_button = st.form_submit_button("Iniciar Sesión")
        with col2:
            register_button = st.form_submit_button("Registrar")

    if login_button:
        if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
            st.session_state.is_logged_in = True
            st.session_state.is_admin = True
            st.rerun()
        else:
            try:
                list_of_users = AUTH_SHEET.get_all_records()
                user_found = any(user.get('Correo Electrónico') == email and user.get('Contraseña') == password for user in list_of_users)
                if user_found:
                    st.session_state.is_logged_in = True
                    st.session_state.is_admin = False
                    st.session_state.user_email = email
                    st.rerun()
                else:
                    st.error("Correo o contraseña incorrectos.")
            except Exception as e:
                st.error(f"Error al verificar credenciales: {e}")

    if register_button:
        if not email or not password:
            st.warning("Por favor, ingresa un correo y una contraseña.")
            return

        try:
            list_of_emails = AUTH_SHEET.col_values(1)
            if email in list_of_emails or email == ADMIN_EMAIL:
                st.warning("Este correo electrónico ya está registrado.")
                return
            
            AUTH_SHEET.append_row([email, password])
            st.success("Usuario registrado correctamente. Ahora puedes iniciar sesión.")
        except Exception as e:
            st.error(f"Error al registrar el usuario: {e}")

def proposal_page():
    st.title("Sistema de Postulación de Expertos - Congreso")
    
    tab_titles = ["👤 Información Personal", "🎙️ Propuesta de Sesión", "📄 Archivos Adjuntos", "➡️ Enviar Propuesta"]
    if st.session_state.is_admin:
        tab_titles.append("📊 Precalificación")
        
    tabs = st.tabs(tab_titles)

    with tabs[0]: # Información Personal
        st.header("Datos del Candidato")
        with st.form(key='personal_form'):
            st.session_state.name = st.text_input("Nombre Completo: *")
            st.session_state.email = st.text_input("Correo Electrónico: *", value=st.session_state.get('user_email', ''))
            st.session_state.phone = st.text_input("Teléfono:")
            st.session_state.study_level = st.selectbox("Nivel de Estudios: *", options=["Seleccione una opción"] + list(EDUCATION_SCORES.keys()))
            st.session_state.bio = st.text_area("Biografía (resumen profesional): *")
            st.form_submit_button("Guardar Datos")

    with tabs[1]: # Propuesta de Sesión
        st.header("Detalles de la Propuesta")
        with st.form(key='proposal_form'):
            st.session_state.session_title = st.text_input("Título de la Sesión: *")
            st.session_state.session_type = st.selectbox("Tipo de Sesión: *", options=["Seleccione una opción", "Conferencia", "Taller", "Panel de discusión", "Caso de estudio"])
            st.session_state.abstract = st.text_area("Resumen de la Sesión: *")
            st.form_submit_button("Guardar Propuesta")

    with tabs[2]: # Archivos Adjuntos
        st.header("Adjuntos de la Propuesta")
        uploaded_files = st.file_uploader("Cargar CV, presentaciones, etc. (Máx. 5 archivos)", accept_multiple_files=True)
        if len(uploaded_files) > 5:
            st.warning("Solo puedes adjuntar un máximo de 5 archivos.")
            uploaded_files = uploaded_files[:5]
        st.session_state.uploaded_files = uploaded_files

    with tabs[3]: # Enviar Propuesta
        st.header("Enviar Postulación")
        st.info("Presiona el botón de abajo para enviar tu propuesta. Asegúrate de haber completado todos los campos requeridos en las pestañas anteriores.")
        if st.button("✅ Enviar Postulación"):
            if not all([st.session_state.get('name'), st.session_state.get('email'), st.session_state.get('bio'), 
                        st.session_state.get('study_level') and st.session_state.study_level != "Seleccione una opción", 
                        st.session_state.get('session_title'), st.session_state.get('session_type') and st.session_state.session_type != "Seleccione una opción"]):
                st.error("Por favor, completa todos los campos requeridos en las pestañas anteriores.")
            else:
                try:
                    prequalification_score = calculate_score(st.session_state.study_level)
                    
                    proposal_data = {
                        "personal_info": {
                            "name": st.session_state.name,
                            "email": st.session_state.email,
                            "phone": st.session_state.phone,
                            "bio": st.session_state.bio,
                            "study_level": st.session_state.study_level,
                            "prequalification_score": prequalification_score
                        },
                        "proposal_details": {
                            "session_title": st.session_state.session_title,
                            "session_type": st.session_state.session_type,
                            "abstract": st.session_state.abstract
                        }
                    }

                    # Guarda datos en Google Sheets
                    row_data_scores = [
                        proposal_data['personal_info']['name'],
                        proposal_data['personal_info']['email'],
                        proposal_data['personal_info']['study_level'],
                        proposal_data['personal_info']['prequalification_score'],
                        proposal_data['personal_info']['phone'],
                        proposal_data['personal_info']['bio'],
                        proposal_data['proposal_details']['session_title'],
                        proposal_data['proposal_details']['session_type'],
                        proposal_data['proposal_details']['abstract'],
                        ", ".join([f.name for f in st.session_state.uploaded_files])
                    ]
                    DATA_SHEET.append_row(row_data_scores)
                    
                    st.success("¡Tu propuesta ha sido enviada correctamente!")
                    st.balloons()
                    st.session_state.is_logged_in = False
                    st.rerun()
                except Exception as e:
                    st.error(f"Ocurrió un error inesperado al procesar la postulación: {e}")

    if st.session_state.is_admin:
        with tabs[4]: # Precalificación
            st.header("Candidatos Precalificados")
            try:
                records = DATA_SHEET.get_all_records()
                qualified_records = [rec for rec in records if 'Puntaje' in rec and isinstance(rec.get('Puntaje'), (int, float))]
                sorted_records = sorted(qualified_records, key=lambda x: x.get('Puntaje', 0), reverse=True)
                
                if sorted_records:
                    st.dataframe(sorted_records)
                else:
                    st.info("Aún no hay candidatos precalificados.")
            except Exception as e:
                st.error(f"Error al cargar la tabla de precalificación: {e}")

def main():
    if "is_logged_in" not in st.session_state:
        st.session_state.is_logged_in = False
    
    if st.session_state.is_logged_in:
        proposal_page()
    else:
        auth_page()

if __name__ == "__main__":
    main()