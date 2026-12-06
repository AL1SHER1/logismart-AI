import requests
import streamlit as st
import time

def settings():
    return st.secrets['SUPABASE_URL'].rstrip('/'), st.secrets['SUPABASE_KEY']

def auth_request(path, payload):
    url, key = settings()
    r = requests.post(url+'/auth/v1/'+path, headers={'apikey':key}, json=payload, timeout=20)
    r.raise_for_status()
    return r.json()

def save_session(data):
    st.session_state['auth_session'] = data
    st.session_state['auth_expiry'] = time.time()+data.get('expires_in',3600)

def require_login():
    try:
        settings()
    except Exception:
        st.error('Настройте SUPABASE_URL и SUPABASE_KEY в Secrets.')
        st.stop()
    if 'auth_session' in st.session_state:
        if time.time() > st.session_state['auth_expiry']-90:
            try:
                save_session(auth_request('token?grant_type=refresh_token', {'refresh_token':st.session_state['auth_session']['refresh_token']}))
            except Exception:
                st.session_state.clear()
                st.rerun()
        return
    st.title('LogiSmart AI')
    st.caption('Личный кабинет логистической системы')
    mode=st.radio('Действие',['Вход','Регистрация'],horizontal=True)
    with st.form('auth'):
        email=st.text_input('Электронная почта')
        password=st.text_input('Пароль',type='password')
        st.caption('Администратор может просматривать данные аккаунтов. Для ИИ-анализа часть данных заказа передается Gemini.')
        if st.form_submit_button(mode,type='primary'):
            try:
                if mode=='Регистрация':
                    if len(password)<8:
                        st.error('Пароль должен содержать не менее 8 символов.')
                        st.stop()
                    data=auth_request('signup',{'email':email.strip(),'password':password})
                else:
                    data=auth_request('token?grant_type=password',{'email':email.strip(),'password':password})
                if data.get('access_token'):
                    save_session(data)
                    st.rerun()
                else:
                    st.success('Проверьте почту для подтверждения регистрации, затем войдите.')
           except requests.RequestException as e:
    if e.response is not None:
        st.error(f"Ошибка Supabase: HTTP {e.response.status_code}")
        st.code(e.response.text)
    else:
        st.error("Не удалось подключиться к Supabase.")
    st.stop()

def logout():
    try:
        url,key=settings()
        requests.post(url+'/auth/v1/logout?scope=local',headers={'apikey':key,'Authorization':'Bearer '+st.session_state['auth_session']['access_token']},timeout=10)
    except requests.RequestException:
        pass
    st.session_state.clear()
    st.rerun()
