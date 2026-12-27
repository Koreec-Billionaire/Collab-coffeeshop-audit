import streamlit as st
import pandas as pd
from google import genai
from google.genai import types

st.set_page_config(page_title="HoReCa Аналитик Отзывов", page_icon="☕", layout="wide")

st.title("☕ ИИ-аудит отзывов из 2ГИС для HoReCa")
st.markdown("Загрузите CSV из **Instant Data Scraper** или вставьте текст через **COPY ALL**, чтобы получить готовый отчет для владельца заведения.")

if "GEMINI_API_KEY" not in st.secrets:
    st.error("Не найден GEMINI_API_KEY. Добавьте его в Advanced settings -> Secrets на Streamlit Cloud.")
    st.stop()

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

place_name = st.text_input("Название заведения", placeholder="Например: Кофейня Collab")

tab1, tab2 = st.tabs(["📁 Загрузить CSV / Excel файл", "📋 Вставить скопированный текст (COPY ALL)"])

raw_reviews_text = ""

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
            
            st.caption(f"Загружено строк: {len(df_clean)}. Предпросмотр очищенных данных:")
            st.dataframe(df_clean.head(5), use_container_width=True)
            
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
        height=220, 
        placeholder="Нажмите COPY ALL в Instant Data Scraper и вставьте сюда..."
    )
    if pasted_text.strip():
        raw_reviews_text = pasted_text.strip()

SYSTEM_PROMPT = """
Ты — ведущий операционный аудитор и консультант в сфере HoReCa (кофейни, рестораны, отели).
Тебе передают сырую выгрузку отзывов гостей из 2ГИС (в данных могут встречаться имена гостей, даты, оценки, тексты отзывов и официальные ответы заведения; игнорируй технический мусор интерфейса вроде кнопок "Полезно" или "Подробнее").

Твоя задача — составить четкий, практичный аналитический отчет для владельца или управляющего заведения. Пиши живым деловым языком, без воды, опираясь строго на факты из отзывов.

Структура отчета (используй Markdown):

### 1. Общая картина и настроение гостей
- Примерное соотношение позитива, нейтральных оценок и негатива.
- Главный вывод в 2–3 предложениях: за что заведение любят и почему уходят недовольными.

### 2. Топ-5 «узких мест» и повторяющихся жалоб (Точки потери выручки)
Выдели до 5 конкретных проблем (например: долгая отдача, температура кофе, грубость на кассе, сухие десерты, грязь в зале). Для каждой проблемы укажи:
- **Суть проблемы** и как часто она встречается.
- **Короткая цитата** из реального отзыва для доказательства.

### 3. Топ-3 сильные стороны (На чем строится лояльность)
- Что гости хвалят чаще всего и что нужно масштабировать в маркетинге.

### 4. Аудит работы с отзывами (Реакция заведения)
- Отвечает ли заведение на негатив? Насколько ответы живые или это сухие шаблоны?

### 5. План действий на ближайшие 7 дней (Быстрые победы)
- Дай 3 конкретных, недорогих управленческих шага, которые закроют главные жалобы уже на этой неделе.

### 6. Готовые шаблоны ответов на сложные отзывы
- Напиши 2 примера человечных, нешаблонных ответов на самые острые жалобы из этой выгрузки, чтобы вернуть недовольных гостей.
"""

if st.button("🚀 Сгенерировать отчет для владельца", type="primary", use_container_width=True):
    if not raw_reviews_text:
        st.warning("Сначала загрузите CSV-файл или вставьте текст отзывов.")
    else:
        title = place_name.strip() if place_name.strip() else "Заведение (без названия)"
        with st.spinner("Анализирую отзывы и формирую управленческие выводы..."):
            try:
                user_message = f"Заведение: {title}\n\nВыгрузка отзывов:\n{raw_reviews_text[:150000]}"
                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",",
                    contents=user_message,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.4,
                    ),
                )
                
                report_md = f"# Аудит репутации и клиентского опыта: {title}\n\n{response.text}"
                
                st.success("Отчет готов!")
                st.markdown("---")
                st.markdown(report_md)
                st.markdown("---")
                
                st.download_button(
                    label="📥 Скачать готовый отчет (.md)",
                    data=report_md,
                    file_name=f"audit_{title.replace(' ', '_')}.md",
                    mime="text/markdown",
                )
            except Exception as e:
                st.error(f"Ошибка при обращении к Gemini API: {e}")
