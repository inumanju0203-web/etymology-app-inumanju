import json
import os
from datetime import datetime

from google import genai
import gspread
import streamlit as st

# ==========================================
# 基本設定
# ==========================================
st.set_page_config(
    page_title="語源ノート",
    page_icon="🌱",
    layout="centered",
)

# ==========================================
# Google スプレッドシート接続
# ==========================================
@st.cache_resource
def get_worksheet(tab_name: str):
    creds = dict(st.secrets["gcp_service_account"])
    gc = gspread.service_account_from_dict(creds)
    sh = gc.open_by_url(st.secrets["SHEET_URL"])
    return sh.worksheet(tab_name)


def load_history():
    try:
        ws = get_worksheet("etymology")
        rows = ws.get_all_records()
        items = []
        for r in reversed(rows):  # 新しい順に表示
            items.append({
                "word": str(r.get("word", "")).strip(),
                "meaning": str(r.get("meaning", "")).strip(),
                "parts": json.loads(r.get("parts_json", "[]") or "[]"),
                "story": str(r.get("story", "")).strip(),
                "related": json.loads(r.get("related_json", "[]") or "[]"),
                "saved_at": str(r.get("saved_at", "")).strip(),
            })
        return items
    except Exception as e:
        st.warning(f"履歴の読み込みに失敗しました: {e}")
        return []


def save_word_to_sheet(data: dict):
    ws = get_worksheet("etymology")
    ws.append_row([
        data.get("word", ""),
        data.get("meaning", ""),
        json.dumps(data.get("parts", []), ensure_ascii=False),
        data.get("story", ""),
        json.dumps(data.get("related", []), ensure_ascii=False),
        data.get("saved_at", ""),
    ])


# ==========================================
# パステルCSS（スマホ最適化・ダークモード対策済み）
# ==========================================
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Zen+Maru+Gothic:wght@500;700&display=swap');

.stApp, h1, h2, h3, p, label, input, button, div {
    font-family: 'Zen Maru Gothic', sans-serif !important;
    color: #334155 !important;
}
.stAppDeployButton, footer { display: none !important; }

.etym-card {
    background: #FFFFFF !important;
    border: 1.5px solid #DCE5F0 !important;
    border-radius: 18px;
    padding: 18px;
    margin: 12px 0;
    box-shadow: 0 4px 12px rgba(123, 167, 225, 0.12);
}
.etym-word {
    font-size: 26px;
    font-weight: 700;
    color: #334155 !important;
    margin-bottom: 4px;
}
.etym-meaning {
    font-size: 15px;
    color: #5E8AC7 !important;
    font-weight: 700;
    margin-bottom: 12px;
}
.part-row { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.part-tag { display: inline-flex; flex-direction: column; align-items: center; padding: 6px 14px; border-radius: 14px; font-size: 13px; }
.part-prefix { background: #E8F4FD !important; border: 1px solid #B6D8F2 !important; color: #2B5B84 !important; }
.part-root   { background: #FEF3C7 !important; border: 1px solid #FCD34D !important; color: #92400E !important; }
.part-suffix { background: #E6F6EC !important; border: 1px solid #A7E3BE !important; color: #1E6B42 !important; }
.part-text { font-weight: 700; font-size: 15px; }
.part-mean { font-size: 11px; }
.etym-story {
    background: #F4F7FA !important;
    border-radius: 12px;
    padding: 10px 14px;
    font-size: 13.5px;
    color: #334155 !important;
    line-height: 1.5;
    margin-bottom: 12px;
}
.related-wrap { display: flex; flex-wrap: wrap; gap: 6px; }
.related-pill {
    background: #F0F4F8 !important;
    color: #4A6FA5 !important;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
}

.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #7BA7E1 0%, #9BBCE8 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 14px !important;
    box-shadow: 0 3px 0 #5E8AC7 !important;
    font-weight: 700 !important;
}
.stButton > button[kind="primary"] p,
.stButton > button[kind="primary"] div {
    color: #FFFFFF !important;
}
</style>
""",
    unsafe_allow_html=True,
)


def analyze_etymology(word: str, api_key: str):
    client = genai.Client(api_key=api_key)
    prompt = f"""英単語「{word}」の語源・成り立ちをわかりやすく分解してください。
必ず以下のJSON形式のみを返してください（マークダウンの```は不要）。

{{
  "word": "{word}",
  "meaning": "簡潔な日本語の意味",
  "parts": [
    {{"type": "prefix", "text": "接頭辞(なければ省略)", "meaning": "意味"}},
    {{"type": "root", "text": "語根", "meaning": "意味"}},
    {{"type": "suffix", "text": "接尾辞(なければ省略)", "meaning": "意味"}}
  ],
  "story": "なぜその意味になるのか1〜2文でイメージ解説",
  "related": ["同じ語根の単語1 (意味)", "単語2 (意味)", "単語3 (意味)"]
}}
"""
    res = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    text = res.text.strip()
    if text.startswith("```"):
        text = text.strip("`").replace("json", "", 1).strip()
    return json.loads(text)


def render_etym_card(item: dict):
    parts_html = ""
    for p in item.get("parts", []):
        p_type = p.get("type", "root")
        css_cls = "part-prefix" if p_type == "prefix" else ("part-suffix" if p_type == "suffix" else "part-root")
        parts_html += (
            f'<div class="part-tag {css_cls}">'
            f'<span class="part-text">{p.get("text", "")}</span>'
            f'<span class="part-mean">{p.get("meaning", "")}</span>'
            f"</div>"
        )
    related_html = "".join(f'<span class="related-pill">{r}</span>' for r in item.get("related", []))
    st.markdown(
        f"""
        <div class="etym-card">
            <div class="etym-word">{item.get("word", "")}</div>
            <div class="etym-meaning">{item.get("meaning", "")}</div>
            <div class="part-row">{parts_html}</div>
            <div class="etym-story">💡 {item.get("story", "")}</div>
            <div class="related-wrap">{related_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ==========================================
# メインUI
# ==========================================
st.title("語源ノート")
api_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))

if "history" not in st.session_state:
    st.session_state.history = load_history()

tab_search, tab_history = st.tabs(["🔍 調べる", f"📖 記録 ({len(st.session_state.history)})"])

with tab_search:
    with st.form("search_form", clear_on_submit=False):
        query = st.text_input("英単語を入力", placeholder="例: transport, predict, export")
        submitted = st.form_submit_button("成り立ちを分解する", type="primary", use_container_width=True)

    if submitted and query.strip():
        if not api_key:
            st.error("Secrets に GEMINI_API_KEY が設定されていません。")
        else:
            with st.spinner("語源を分解中..."):
                try:
                    data = analyze_etymology(query.strip(), api_key)
                    data["saved_at"] = datetime.now().strftime("%Y/%m/%d %H:%M")
                    save_word_to_sheet(data)
                    st.session_state.history.insert(0, data)
                    st.session_state.latest = data
                    st.toast("スプレッドシートに記録しました！")
                    st.rerun()
                except Exception as e:
                    st.error(f"解析・保存に失敗しました: {e}")

    if "latest" in st.session_state:
        render_etym_card(st.session_state.latest)

with tab_history:
    if st.button("🔄 最新データを読み込み直す", use_container_width=True):
        st.session_state.history = load_history()
        st.rerun()

    if not st.session_state.history:
        st.info("まだ記録がありません。タブ1で単語を調べてみましょう！")
    else:
        for h in st.session_state.history:
            with st.expander(f"{h['word']} — {h['meaning']}  ({h.get('saved_at', '')})"):
                render_etym_card(h)
