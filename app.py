import io
import re
import streamlit as st
import pandas as pd
from docx import Document
from docx.shared import Pt
from google import genai
from google.genai import types

st.set_page_config(
    page_title="HoReCa Pulse | ИИ-аудит отзывов",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
    <style>
    .main-header {font-size: 2.2rem; font-weight: 700; margin-bottom: 0.2rem;}
    .sub-header {color: #9e9e9e; font-size: 1.05rem; margin-bottom: 1.5rem;}
    </style>
""", unsafe_allow_html=True)

if "GEMINI_API_KEY" not in st.secrets:
    st.error("Не найден GEMINI_API_KEY. Добавьте его в Advanced settings -> Secrets на Streamlit Cloud.")
    st.stop()

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

def create_docx(report_text: str) -> bytes:
    doc = Document()
    style = doc.styles['Normal']
    style.font.name = 'Arial'
    style.font.size = Pt(11)

    for line in report_text.split('\n'):
        clean_line = line.strip()
        if not clean_line:
            continue
        if clean_line.startswith('# '):
            doc.add_heading(clean_line[2:], level=1)
        elif clean_line.startswith('### '):
            doc.add_heading(clean_line[4:], level=2)
        elif clean_line.startswith('## '):
            doc.add_heading(clean_line[3:], level=2)
        elif clean_line.startswith('- ') or clean_line.startswith('* '):
            p = doc.add_paragraph(style='List Bullet')
            parts = re.split(r'(\*\*.*?\*\*)', clean_line[2:])
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    run = p.add_run(part[2:-2])
                    run.bold = True
                else:
                    p.add_run(part)
        else:
            p = doc.add_paragraph()
            parts = re.split(r'(\*\*.*?\*\*)', clean_line)
            for part in parts:
                if part.startswith('**') and part.endswith('**'):
                    run = p.add_run(part[2:-2])
                    run.bold = True
                else:
                    p.add_run(part)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()

# --- БОКОВАЯ ПАНЕЛЬ НАСТРОЕК ---
with st.sidebar:
    st.header("⚙️ Параметры аудита")
    business_type = st.selectbox(
        "Формат заведения",
        ["Кофейня / Пекарня", "Ресторан / Кафе", "Отель / Бутик-отель", "Бар / Лаунж"]
    )
    audit_focus = st.selectbox(
        "Главный акцент проверки",
        [
            "Комплексный аудит (всё сразу)",
            "Сервис, бариста и работа персонала",
            "Качество напитков, кухни и порций",
            "Скорость отдачи, чистота и атмосфера"
        ]
    )
    report_lang = st.radio(
        "Язык готового отчета",
        ["Русский", "Казахский", "Английский"]
    )
    st.divider()
    st.caption("💡 Совет: выгружайте от 50 до 200 свежих отзывов из 2ГИС для максимальной точности выводов.")

# --- ОСНОВНОЙ ЭКРАН ---
st.markdown('<div class="main-header">☕ HoReCa Pulse: ИИ-аудит репутации</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Превращаем сырые отзывы из 2ГИС в управленческие решения и точки роста выручки</div>', unsafe_allow_html=True)

col_input1, col_input2 = st.columns([2, 1])
with col_input1:
    place_name = st.text_input("Название заведения", placeholder="Например: Кофейня Collab")
with col_input2:
    city_name = st.text_input("Город / Локация", value="Алматы")

tab1, tab2 = st.tabs(["📁 Загрузить CSV / Excel файл", "📋 Вставить скопированный текст (COPY ALL)"])

raw_reviews_text = ""
reviews_count = 0

with tab1:
    uploaded_file = st.file_uploader("Выберите файл из Instant Data Scraper", type=["csv", "xlsx"])
    if uploaded_file is not None:
        try:
            if uploaded_file.name.endswith(".csv"):
                df = pd.read_csv(uploaded_file)
            else:
                df = pd.read_excel(uploaded_file)
            
            clean_cols = [
                col for col in df.columns 
                if not df[col].astype(str).str.contains("http|d-assets|cachizer", case=False, na=False).any()
            ]
            df_clean = df[clean_cols].dropna(how="all")
            reviews_count = len(df_clean)
            
            with st.expander(f"👀 Посмотреть очищенную таблицу ({reviews_count} строк)", expanded=False):
                st.dataframe(df_clean.head(10), use_container_width=True)
            
            rows_list = []
            for _, row in df_clean.iterrows():
                row_str = " | ".join([str(val).strip() for val in row.values if pd.notna(val) and str(val).strip() != ""])
                if len(row_str) > 10:
                    rows_list.append(row_str)
            raw_reviews_text = "\n---\n".join(rows_list)
        except Exception as e:
            st.error(f"Ошибка при чтении файла: {e}")

with tab2:
    pasted_text = st.text_area(
        "Вставьте данные сюда (Ctrl + V)", 
        height=200, 
        placeholder="Нажмите COPY ALL в Instant Data Scraper и вставьте сюда..."
    )
    if pasted_text.strip():
        raw_reviews_text = pasted_text.strip()
        reviews_count = len(raw_reviews_text.split("\n"))

# Жесткая привязка языка
LANG_RULES = {
    "Русский": "Пиши весь отчет, все заголовки и выводы строго на РУССКОМ языке.",
    "Казахский": "Есептің барлық мәтінін, тақырыптарын және қорытындыларын ТЕК ҚАЗАҚ ТІЛІНДЕ жаз. Орыс тілін қолданба (тек пікірлерден алынған түпнұсқа дәйексөздерді ғана аудармай немесе қазақша түсіндірмесімен бер).",
    "Английский": "Write the entire report, all headings, and conclusions strictly in ENGLISH. Do not use Russian."
}

DOC_TITLES = {
    "Русский": "Операционный аудит репутации",
    "Казахский": "Бедел мен клиенттік тәжірибенің операциялық аудиті",
    "Английский": "Operational Reputation & CX Audit"
}

SYSTEM_PROMPT = f"""
Ты — жесткий, прагматичный операционный директор (COO) и аудитор качества в сфере HoReCa (специализация: {business_type}).
КРИТИЧЕСКОЕ ТРЕБОВАНИЕ ПО ЯЗЫКУ: {LANG_RULES[report_lang]}
Главный фокус текущего аудита: {audit_focus}.

Правила анализа:
1. Игнорируй технический мусор выгрузки 2ГИС (кнопки "Полезно", "Отзыв подтвержден", счетчики просмотров).
2. Никакой «воды» и общих фраз. Пиши фактами, цифрами и конкретными действиями.
3. Опирайся исключительно на предоставленные отзывы. Переведи названия всех 6 разделов ниже на целевой язык отчета ({report_lang})!

Структура отчета (используй Markdown и переведи заголовки на {report_lang}):

### 1. Сводка и индекс лояльности
- Оценка ситуации (2 четких предложения: главная суперсила и главная дыра).
- Распределение настроений (примерный % позитивных, нейтральных и негативных отзывов).

### 2. Топ-5 конкретных «узких мест» (Где бизнес теряет деньги)
Выдели до 5 реальных повторяющихся проблем (с учетом фокуса: {audit_focus}). Для каждой:
- Проблема и масштаб (частота упоминаний).
- Факт (точная короткая цитата из отзыва).
- Цена ошибки (как бьет по повторным визитам или чеку).

### 3. Топ-3 точки опоры (Что продавать в маркетинге)
- Конкретные позиции меню, детали интерьера или фишки сервиса, за которыми гости возвращаются.

### 4. Аудит обратной связи (Как отвечает заведение)
- Отвечает ли администрация на негатив и насколько живо.

### 5. План «Быстрых побед» на 7 дней (Чек-лист для управляющего)
- 3 конкретных операционных действия без больших затрат, которые можно внедрить завтра.

### 6. Готовые ответы на 2 самых острых негативных отзыва
- 2 сильных, человечных ответа от лица управляющего на реальные жалобы из этой выгрузки (на языке отчета: {report_lang}).
"""

if st.button("🚀 Сформировать управленческий аудит", type="primary", use_container_width=True):
    if not raw_reviews_text:
        st.warning("Сначала загрузите CSV-файл или вставьте текст отзывов.")
    else:
        title = place_name.strip() if place_name.strip() else "Заведение"
        with st.spinner("Провожу операционный аудит отзывов..."):
            try:
                user_message = (
                    f"ВАЖНО: Сформируй весь отчет строго на языке: {report_lang}. {LANG_RULES[report_lang]}\n\n"
                    f"Заведение: {title} (Город: {city_name})\n"
                    f"Формат: {business_type}\n\n"
                    f"Выгрузка отзывов:\n{raw_reviews_text[:150000]}"
                )
                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=user_message,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.2,
                    ),
                )
                
                st.success("Аудит успешно сформирован!")
                
                m1, m2, m3 = st.columns(3)
                m1.metric("Объект проверки", title)
                m2.metric("Обработано записей", f"~{reviews_count}")
                m3.metric("Язык отчета", report_lang)
                
                st.divider()
                report_md = f"# {DOC_TITLES[report_lang]}: {title} ({city_name})\n\n{response.text}"
                st.markdown(report_md)
                st.divider()
                
                docx_bytes = create_docx(report_md)
                
                st.download_button(
                    label="📥 Скачать красивый отчет в Word (.docx)",
                    data=docx_bytes,
                    file_name=f"Audit_{title.replace(' ', '_')}_{report_lang}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    use_container_width=True
                )
            except Exception as e:
                st.error(f"Ошибка при обращении к Gemini API: {e}")
